from __future__ import annotations

from typing import Dict, List, Tuple

from src.exceptions import NotFoundError, ValidationError
from src.models.entities import (
    Payout,
    PayoutStatus,
    PayoutType,
    Sale,
    SaleStatus,
    generate_id,
)
from src.repository.database import Database


class ReconciliationService:
    """Handles admin reconciliation and final payout calculation."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def reconcile_sale(self, sale_id: str, new_status: SaleStatus) -> Sale:
        sale = self.db.get_sale(sale_id)
        if not sale:
            raise NotFoundError(f"Sale {sale_id} not found")

        if sale.reconciled:
            raise ValidationError(f"Sale {sale_id} has already been reconciled")

        if new_status == SaleStatus.PENDING:
            raise ValidationError("Reconciliation status must be approved or rejected")

        sale.status = new_status
        self.db.save_sale(sale)
        return sale

    def calculate_final_payout(self, user_id: str) -> Tuple[float, List[Dict], Payout | None]:
        unreconciled_sales = self.db.list_unreconciled_non_pending_sales(user_id)
        if not unreconciled_sales:
            raise ValidationError(f"No reconciled sales pending final payout for user {user_id}")

        breakdown: List[Dict] = []
        total_final_payout = 0.0

        for sale in unreconciled_sales:
            adjustment = self._calculate_sale_adjustment(sale)
            breakdown.append(
                {
                    "sale_id": sale.sale_id,
                    "status": sale.status.value,
                    "earning": sale.earning,
                    "advance_paid": sale.advance_paid,
                    "final_adjustment": adjustment,
                }
            )
            total_final_payout += adjustment
            sale.reconciled = True
            self.db.save_sale(sale)

        total_final_payout = round(total_final_payout, 2)

        payout = None
        if total_final_payout != 0:
            payout = Payout(
                payout_id=generate_id("payout"),
                user_id=user_id,
                payout_type=PayoutType.FINAL,
                amount=total_final_payout,
                status=PayoutStatus.SUCCESS,
            )
            self.db.save_payout(payout)

            user = self.db.get_or_create_user(user_id)
            user.withdrawable_balance = round(user.withdrawable_balance + total_final_payout, 2)
            self.db.save_user(user)

        return total_final_payout, breakdown, payout

    @staticmethod
    def _calculate_sale_adjustment(sale: Sale) -> float:
        if sale.status == SaleStatus.APPROVED:
            return round(sale.earning - sale.advance_paid, 2)
        if sale.status == SaleStatus.REJECTED:
            return round(-sale.advance_paid, 2)
        raise ValidationError(f"Sale {sale.sale_id} cannot be included in final payout")
