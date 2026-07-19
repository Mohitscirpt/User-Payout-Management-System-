from __future__ import annotations

from typing import List

from fastapi import FastAPI, HTTPException

from src.exceptions import NotFoundError, PayoutSystemError, ValidationError, WithdrawalCooldownError
from src.models.schemas import (
    AdvancePayoutJobResponse,
    BulkCreateSalesRequest,
    CreateSaleRequest,
    FinalPayoutResponse,
    PayoutRecoveryResponse,
    PayoutResponse,
    ReconcileSaleRequest,
    SaleResponse,
    UserBalanceResponse,
    WithdrawRequest,
    WithdrawalResponse,
)
from src.models.entities import SaleStatus
from src.repository.database import Database
from src.services.advance_payout_service import AdvancePayoutService
from src.services.payout_recovery_service import PayoutRecoveryService
from src.services.reconciliation_service import ReconciliationService
from src.services.withdrawal_service import WithdrawalService

app = FastAPI(
    title="User Payout Management System",
    description=(
        "Affiliate sales payout system with advance payouts, reconciliation, and recovery.\n\n"
        "**Important for manual testing:**\n"
        "1. Create sales ONE BY ONE or use `POST /sales/bulk` for multiple sales.\n"
        "2. Use `sale_id` from create response (NOT user_id) in reconcile/get sale APIs.\n"
        "3. Status must be lowercase: `pending`, `approved`, `rejected` (Approved also works).\n"
        "4. Follow order: create sales -> advance payout -> reconcile each sale -> final payout."
    ),
    version="1.0.0",
)

db = Database()
advance_service = AdvancePayoutService(db)
reconciliation_service = ReconciliationService(db)
withdrawal_service = WithdrawalService(db)
recovery_service = PayoutRecoveryService(db)


def _sale_to_response(sale) -> SaleResponse:
    return SaleResponse(
        sale_id=sale.sale_id,
        user_id=sale.user_id,
        brand=sale.brand,
        status=sale.status,
        earning=sale.earning,
        advance_paid=sale.advance_paid,
        reconciled=sale.reconciled,
        created_at=sale.created_at,
    )


def _payout_to_response(payout) -> PayoutResponse:
    return PayoutResponse(
        payout_id=payout.payout_id,
        user_id=payout.user_id,
        payout_type=payout.payout_type,
        amount=payout.amount,
        status=payout.status,
        sale_id=payout.sale_id,
        created_at=payout.created_at,
    )


def _handle_error(error: PayoutSystemError) -> HTTPException:
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, WithdrawalCooldownError):
        return HTTPException(status_code=429, detail=str(error))
    return HTTPException(status_code=400, detail=str(error))


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.post("/sales", response_model=SaleResponse, status_code=201)
def create_sale(request: CreateSaleRequest) -> SaleResponse:
    """Create ONE pending sale. Call this 3 times for 3 sales, or use POST /sales/bulk."""
    sale = db.create_sale(request.user_id, request.brand, request.earning)
    return _sale_to_response(sale)


@app.post("/sales/bulk", response_model=List[SaleResponse], status_code=201)
def create_sales_bulk(request: BulkCreateSalesRequest) -> List[SaleResponse]:
    """Create multiple pending sales in one request."""
    created = []
    for sale_request in request.sales:
        sale = db.create_sale(sale_request.user_id, sale_request.brand, sale_request.earning)
        created.append(_sale_to_response(sale))
    return created


@app.get("/sales", response_model=List[SaleResponse])
def list_sales(user_id: str | None = None) -> List[SaleResponse]:
    return [_sale_to_response(sale) for sale in db.list_sales(user_id=user_id)]


@app.get("/sales/{sale_id}", response_model=SaleResponse)
def get_sale(sale_id: str) -> SaleResponse:
    """Use sale_id from POST /sales response (example: sale_a1b2c3). Do NOT use user_id here."""
    sale = db.get_sale(sale_id)
    if not sale:
        raise HTTPException(status_code=404, detail=f"Sale {sale_id} not found")
    return _sale_to_response(sale)


@app.post("/jobs/advance-payout", response_model=AdvancePayoutJobResponse)
def run_advance_payout_job(user_id: str | None = None) -> AdvancePayoutJobResponse:
    try:
        payouts, total_amount = advance_service.run_advance_payout_job(user_id=user_id)
    except ValidationError as error:
        raise _handle_error(error) from error

    return AdvancePayoutJobResponse(
        processed_sales=len(payouts),
        total_advance_amount=total_amount,
        payouts=[_payout_to_response(payout) for payout in payouts],
    )


@app.patch("/sales/{sale_id}/reconcile", response_model=SaleResponse)
def reconcile_sale(sale_id: str, request: ReconcileSaleRequest) -> SaleResponse:
    """Reconcile ONE sale at a time. sale_id is required (not user_id)."""
    try:
        sale = reconciliation_service.reconcile_sale(sale_id, request.status)
    except PayoutSystemError as error:
        raise _handle_error(error) from error
    return _sale_to_response(sale)


@app.post("/users/{user_id}/final-payout", response_model=FinalPayoutResponse)
def calculate_final_payout(user_id: str) -> FinalPayoutResponse:
    try:
        total, breakdown, payout = reconciliation_service.calculate_final_payout(user_id)
    except PayoutSystemError as error:
        raise _handle_error(error) from error

    if payout is None:
        raise HTTPException(
            status_code=400,
            detail=f"Final payout for user {user_id} resulted in zero adjustment",
        )

    return FinalPayoutResponse(
        user_id=user_id,
        total_final_payout=total,
        breakdown=breakdown,
        payout=_payout_to_response(payout),
    )


@app.get("/users/{user_id}/balance", response_model=UserBalanceResponse)
def get_user_balance(user_id: str) -> UserBalanceResponse:
    user = db.get_or_create_user(user_id)
    return UserBalanceResponse(
        user_id=user.user_id,
        withdrawable_balance=user.withdrawable_balance,
        last_withdrawal_at=user.last_withdrawal_at,
    )


@app.post("/users/{user_id}/withdraw", response_model=WithdrawalResponse)
def withdraw(user_id: str, request: WithdrawRequest) -> WithdrawalResponse:
    try:
        payout, user = withdrawal_service.withdraw(user_id, request.amount)
    except PayoutSystemError as error:
        raise _handle_error(error) from error

    return WithdrawalResponse(
        payout=_payout_to_response(payout),
        remaining_balance=user.withdrawable_balance,
    )


@app.get("/users/{user_id}/payouts", response_model=List[PayoutResponse])
def list_user_payouts(user_id: str) -> List[PayoutResponse]:
    return [_payout_to_response(payout) for payout in db.list_payouts(user_id=user_id)]


@app.post("/payouts/{payout_id}/recover", response_model=PayoutRecoveryResponse)
def recover_failed_payout(payout_id: str) -> PayoutRecoveryResponse:
    try:
        payout, user = recovery_service.recover_failed_payout(payout_id)
    except PayoutSystemError as error:
        raise _handle_error(error) from error

    return PayoutRecoveryResponse(
        payout=_payout_to_response(payout),
        restored_balance=user.withdrawable_balance,
    )

