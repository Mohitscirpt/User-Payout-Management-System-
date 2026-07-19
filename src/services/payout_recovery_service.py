from __future__ import annotations

from src.exceptions import NotFoundError, ValidationError
from src.models.entities import Payout, PayoutStatus, User
from src.repository.database import Database

RECOVERABLE_STATUSES = {
    PayoutStatus.FAILED,
    PayoutStatus.CANCELLED,
    PayoutStatus.REJECTED,
}


class PayoutRecoveryService:
    """Credits failed/cancelled/rejected payouts back to withdrawable balance."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def recover_failed_payout(self, payout_id: str) -> tuple[Payout, User]:
        payout = self.db.get_payout(payout_id)
        if not payout:
            raise NotFoundError(f"Payout {payout_id} not found")

        if payout.status not in RECOVERABLE_STATUSES:
            raise ValidationError(
                f"Payout {payout_id} with status '{payout.status.value}' is not eligible for recovery"
            )

        if payout.status == PayoutStatus.SUCCESS:
            raise ValidationError("Successful payouts cannot be recovered through this flow")

        user = self.db.get_or_create_user(payout.user_id)
        user.withdrawable_balance = round(user.withdrawable_balance + payout.amount, 2)
        self.db.save_user(user)

        payout.status = PayoutStatus.SUCCESS
        self.db.save_payout(payout)

        return payout, user

    def mark_payout_failed(self, payout_id: str, failure_status: PayoutStatus) -> Payout:
        if failure_status not in RECOVERABLE_STATUSES:
            raise ValidationError(
                f"Failure status must be one of: {', '.join(status.value for status in RECOVERABLE_STATUSES)}"
            )

        payout = self.db.get_payout(payout_id)
        if not payout:
            raise NotFoundError(f"Payout {payout_id} not found")

        payout.status = failure_status
        return self.db.save_payout(payout)
