from __future__ import annotations

from typing import List, Tuple

from src.exceptions import NotFoundError, ValidationError
from src.models.entities import (
    ADVANCE_PAYOUT_RATE,
    Payout,
    PayoutStatus,
    PayoutType,
    Sale,
    generate_id,
)
from src.repository.database import Database


class AdvancePayoutService:
    """Processes 10% advance payouts for eligible pending sales."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def run_advance_payout_job(self, user_id: str | None = None) -> Tuple[List[Payout], float]:
        eligible_sales = self.db.list_pending_sales_without_advance(user_id=user_id)
        payouts: List[Payout] = []
        total_amount = 0.0

        for sale in eligible_sales:
            payout, amount = self._process_sale_advance(sale)
            payouts.append(payout)
            total_amount += amount

        return payouts, total_amount

    def _process_sale_advance(self, sale: Sale) -> Tuple[Payout, float]:
        if sale.advance_paid > 0 or sale.advance_payout_id:
            raise ValidationError(
                f"Sale {sale.sale_id} already received advance payout of {sale.advance_paid}"
            )

        if sale.status.value != "pending":
            raise ValidationError(f"Sale {sale.sale_id} is not pending")

        advance_amount = round(sale.earning * ADVANCE_PAYOUT_RATE, 2)
        payout = Payout(
            payout_id=generate_id("payout"),
            user_id=sale.user_id,
            payout_type=PayoutType.ADVANCE,
            amount=advance_amount,
            status=PayoutStatus.SUCCESS,
            sale_id=sale.sale_id,
        )
        self.db.save_payout(payout)

        sale.advance_paid = advance_amount
        sale.advance_payout_id = payout.payout_id
        self.db.save_sale(sale)

        user = self.db.get_or_create_user(sale.user_id)
        user.withdrawable_balance = round(user.withdrawable_balance + advance_amount, 2)
        self.db.save_user(user)

        return payout, advance_amount

    def get_sale(self, sale_id: str) -> Sale:
        sale = self.db.get_sale(sale_id)
        if not sale:
            raise NotFoundError(f"Sale {sale_id} not found")
        return sale
