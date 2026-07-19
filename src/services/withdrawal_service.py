from __future__ import annotations

from datetime import datetime, timedelta

from src.exceptions import NotFoundError, ValidationError, WithdrawalCooldownError
from src.models.entities import (
    WITHDRAWAL_COOLDOWN_HOURS,
    Payout,
    PayoutStatus,
    PayoutType,
    User,
    generate_id,
)
from src.repository.database import Database


class WithdrawalService:
    """Handles user withdrawals with 24-hour cooldown enforcement."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def withdraw(self, user_id: str, amount: float, now: datetime | None = None) -> tuple[Payout, User]:
        if amount <= 0:
            raise ValidationError("Withdrawal amount must be greater than zero")

        user = self.db.get_or_create_user(user_id)
        current_time = now or datetime.utcnow()

        self._enforce_cooldown(user, current_time)

        if user.withdrawable_balance < amount:
            raise ValidationError(
                f"Insufficient balance. Available: {user.withdrawable_balance}, requested: {amount}"
            )

        payout = Payout(
            payout_id=generate_id("payout"),
            user_id=user_id,
            payout_type=PayoutType.WITHDRAWAL,
            amount=amount,
            status=PayoutStatus.SUCCESS,
        )
        self.db.save_payout(payout)

        user.withdrawable_balance = round(user.withdrawable_balance - amount, 2)
        user.last_withdrawal_at = current_time
        self.db.save_user(user)

        return payout, user

    def _enforce_cooldown(self, user: User, current_time: datetime) -> None:
        if not user.last_withdrawal_at:
            return

        cooldown_end = user.last_withdrawal_at + timedelta(hours=WITHDRAWAL_COOLDOWN_HOURS)
        if current_time < cooldown_end:
            remaining = cooldown_end - current_time
            hours = remaining.total_seconds() / 3600
            raise WithdrawalCooldownError(
                f"Withdrawal allowed once every {WITHDRAWAL_COOLDOWN_HOURS} hours. "
                f"Try again in {hours:.1f} hours."
            )

    def get_user(self, user_id: str) -> User:
        user = self.db.users.get(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found")
        return user
