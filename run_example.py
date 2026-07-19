"""
Demonstrates the assignment example end-to-end.

Example flow:
1. Create 3 pending sales (earning=40 each)
2. Run advance payout job -> total advance = 12
3. Reconcile sales (1 rejected, 2 approved)
4. Calculate final payout -> total = 68
"""

from src.repository.database import Database
from src.models.entities import SaleStatus
from src.services.advance_payout_service import AdvancePayoutService
from src.services.reconciliation_service import ReconciliationService


def run_example() -> None:
    db = Database()
    advance_service = AdvancePayoutService(db)
    reconciliation_service = ReconciliationService(db)

    user_id = "john_doe"
    brand = "brand_1"

    print("=== User Payout Management System - Assignment Example ===\n")

    print("Step 1: Create pending sales")
    sales = [db.create_sale(user_id, brand, 40.0) for _ in range(3)]
    total_pending = sum(sale.earning for sale in sales)
    print(f"  Created {len(sales)} sales, total pending earnings: Rs.{total_pending}")

    print("\nStep 2: Run advance payout job")
    payouts, advance_total = advance_service.run_advance_payout_job(user_id=user_id)
    print(f"  Advance payouts processed: {len(payouts)}")
    print(f"  Total advance transferred: Rs.{advance_total}")

    print("\nStep 3: Run advance payout job again (idempotency check)")
    repeat_payouts, repeat_total = advance_service.run_advance_payout_job(user_id=user_id)
    print(f"  Additional payouts: {len(repeat_payouts)} (expected 0)")
    print(f"  Additional amount: Rs.{repeat_total} (expected 0)")

    print("\nStep 4: Admin reconciliation")
    reconciliation_service.reconcile_sale(sales[0].sale_id, SaleStatus.REJECTED)
    reconciliation_service.reconcile_sale(sales[1].sale_id, SaleStatus.APPROVED)
    reconciliation_service.reconcile_sale(sales[2].sale_id, SaleStatus.APPROVED)
    print("  Sale 1 -> rejected")
    print("  Sale 2 -> approved")
    print("  Sale 3 -> approved")

    print("\nStep 5: Calculate final payout")
    final_total, breakdown, payout = reconciliation_service.calculate_final_payout(user_id)
    print("  Breakdown:")
    for row in breakdown:
        print(
            f"    {row['status']:8} | earning=Rs.{row['earning']} | "
            f"advance=Rs.{row['advance_paid']} | adjustment=Rs.{row['final_adjustment']}"
        )
    print(f"  Total final payout: Rs.{final_total}")

    user = db.get_or_create_user(user_id)
    print(f"\nFinal withdrawable balance: Rs.{user.withdrawable_balance}")
    print(f"Expected final payout: Rs.68")
    print(f"Expected total balance: Rs.{advance_total + final_total}")


if __name__ == "__main__":
    run_example()
