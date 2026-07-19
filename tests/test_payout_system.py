import pytest
from datetime import datetime, timedelta

from src.models.entities import PayoutStatus, PayoutType, SaleStatus
from src.repository.database import Database
from src.services.advance_payout_service import AdvancePayoutService
from src.services.payout_recovery_service import PayoutRecoveryService
from src.services.reconciliation_service import ReconciliationService
from src.services.withdrawal_service import WithdrawalService
from src.exceptions import ValidationError, WithdrawalCooldownError


@pytest.fixture
def db():
    return Database()


@pytest.fixture
def services(db):
    return {
        "advance": AdvancePayoutService(db),
        "reconciliation": ReconciliationService(db),
        "withdrawal": WithdrawalService(db),
        "recovery": PayoutRecoveryService(db),
        "db": db,
    }


class TestAssignmentExample:
    def test_full_assignment_flow(self, services):
        db = services["db"]
        user_id = "john_doe"

        sales = [db.create_sale(user_id, "brand_1", 40.0) for _ in range(3)]

        payouts, advance_total = services["advance"].run_advance_payout_job(user_id=user_id)
        assert len(payouts) == 3
        assert advance_total == 12.0

        repeat_payouts, repeat_total = services["advance"].run_advance_payout_job(user_id=user_id)
        assert len(repeat_payouts) == 0
        assert repeat_total == 0.0

        services["reconciliation"].reconcile_sale(sales[0].sale_id, SaleStatus.REJECTED)
        services["reconciliation"].reconcile_sale(sales[1].sale_id, SaleStatus.APPROVED)
        services["reconciliation"].reconcile_sale(sales[2].sale_id, SaleStatus.APPROVED)

        final_total, breakdown, payout = services["reconciliation"].calculate_final_payout(user_id)
        assert final_total == 68.0
        assert len(breakdown) == 3
        assert payout is not None

        user = db.get_or_create_user(user_id)
        assert user.withdrawable_balance == 80.0


class TestAdvancePayout:
    def test_advance_is_10_percent_per_sale(self, services):
        db = services["db"]
        sale = db.create_sale("user_a", "brand_1", 30.0)
        payouts, total = services["advance"].run_advance_payout_job()
        assert total == 3.0
        assert sale.sale_id in {p.sale_id for p in payouts}

    def test_advance_not_paid_twice(self, services):
        db = services["db"]
        db.create_sale("user_a", "brand_1", 50.0)
        services["advance"].run_advance_payout_job()
        payouts, total = services["advance"].run_advance_payout_job()
        assert total == 0.0
        assert len(payouts) == 0


class TestFinalPayout:
    def test_approved_sale_remaining_payout(self, services):
        db = services["db"]
        sale = db.create_sale("user_a", "brand_1", 30.0)
        services["advance"].run_advance_payout_job()
        services["reconciliation"].reconcile_sale(sale.sale_id, SaleStatus.APPROVED)
        total, breakdown, _ = services["reconciliation"].calculate_final_payout("user_a")
        assert total == 27.0
        assert breakdown[0]["final_adjustment"] == 27.0

    def test_rejected_sale_negative_adjustment(self, services):
        db = services["db"]
        sale = db.create_sale("user_a", "brand_1", 50.0)
        services["advance"].run_advance_payout_job()
        services["reconciliation"].reconcile_sale(sale.sale_id, SaleStatus.REJECTED)
        total, breakdown, _ = services["reconciliation"].calculate_final_payout("user_a")
        assert total == -5.0
        assert breakdown[0]["final_adjustment"] == -5.0


class TestWithdrawal:
    def test_withdrawal_success(self, services):
        db = services["db"]
        db.get_or_create_user("user_a").withdrawable_balance = 100.0
        payout, user = services["withdrawal"].withdraw("user_a", 40.0)
        assert payout.amount == 40.0
        assert user.withdrawable_balance == 60.0

    def test_withdrawal_cooldown_24_hours(self, services):
        db = services["db"]
        user = db.get_or_create_user("user_a")
        user.withdrawable_balance = 100.0
        now = datetime.utcnow()
        services["withdrawal"].withdraw("user_a", 10.0, now=now)

        with pytest.raises(WithdrawalCooldownError):
            services["withdrawal"].withdraw("user_a", 10.0, now=now + timedelta(hours=12))

        payout, _ = services["withdrawal"].withdraw("user_a", 10.0, now=now + timedelta(hours=24))
        assert payout.amount == 10.0

    def test_insufficient_balance(self, services):
        db = services["db"]
        db.get_or_create_user("user_a").withdrawable_balance = 5.0
        with pytest.raises(ValidationError):
            services["withdrawal"].withdraw("user_a", 10.0)


class TestPayoutRecovery:
    def test_failed_payout_recovery(self, services):
        db = services["db"]
        user = db.get_or_create_user("user_a")
        user.withdrawable_balance = 20.0
        db.save_user(user)

        from src.models.entities import Payout, generate_id

        payout = Payout(
            payout_id=generate_id("payout"),
            user_id="user_a",
            payout_type=PayoutType.WITHDRAWAL,
            amount=15.0,
            status=PayoutStatus.FAILED,
        )
        db.save_payout(payout)

        recovered, updated_user = services["recovery"].recover_failed_payout(payout.payout_id)
        assert recovered.status == PayoutStatus.SUCCESS
        assert updated_user.withdrawable_balance == 35.0
