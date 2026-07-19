from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from src.models.entities import PayoutStatus, PayoutType, SaleStatus


class CreateSaleRequest(BaseModel):
    user_id: str
    brand: str
    earning: float = Field(gt=0)


class ReconcileSaleRequest(BaseModel):
    status: SaleStatus


class WithdrawRequest(BaseModel):
    amount: float = Field(gt=0)


class SaleResponse(BaseModel):
    sale_id: str
    user_id: str
    brand: str
    status: SaleStatus
    earning: float
    advance_paid: float
    reconciled: bool
    created_at: datetime


class PayoutResponse(BaseModel):
    payout_id: str
    user_id: str
    payout_type: PayoutType
    amount: float
    status: PayoutStatus
    sale_id: Optional[str] = None
    created_at: datetime


class UserBalanceResponse(BaseModel):
    user_id: str
    withdrawable_balance: float
    last_withdrawal_at: Optional[datetime] = None


class AdvancePayoutJobResponse(BaseModel):
    processed_sales: int
    total_advance_amount: float
    payouts: List[PayoutResponse]


class FinalPayoutResponse(BaseModel):
    user_id: str
    total_final_payout: float
    breakdown: List[dict]
    payout: PayoutResponse


class WithdrawalResponse(BaseModel):
    payout: PayoutResponse
    remaining_balance: float


class PayoutRecoveryResponse(BaseModel):
    payout: PayoutResponse
    restored_balance: float
