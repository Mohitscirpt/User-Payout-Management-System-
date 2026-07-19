from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from src.models.entities import PayoutStatus, PayoutType, SaleStatus


class CreateSaleRequest(BaseModel):
    user_id: str = Field(examples=["USR001"])
    brand: str = Field(examples=["brand_1"])
    earning: float = Field(gt=0, examples=[500])


class BulkCreateSalesRequest(BaseModel):
    sales: List[CreateSaleRequest] = Field(
        min_length=1,
        examples=[
            [
                {"user_id": "USR001", "brand": "brand_1", "earning": 500},
                {"user_id": "USR001", "brand": "brand_2", "earning": 800},
                {"user_id": "USR001", "brand": "brand_3", "earning": 1200},
            ]
        ],
    )


class ReconcileSaleRequest(BaseModel):
    status: SaleStatus = Field(examples=["approved"])

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value):
        if isinstance(value, str):
            return value.strip().lower()
        return value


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
