from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4


class SaleStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class PayoutType(str, Enum):
    ADVANCE = "advance"
    FINAL = "final"
    WITHDRAWAL = "withdrawal"


class PayoutStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


ADVANCE_PAYOUT_RATE = 0.10
WITHDRAWAL_COOLDOWN_HOURS = 24


def generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


@dataclass
class User:
    user_id: str
    withdrawable_balance: float = 0.0
    last_withdrawal_at: Optional[datetime] = None


@dataclass
class Sale:
    sale_id: str
    user_id: str
    brand: str
    status: SaleStatus
    earning: float
    advance_paid: float = 0.0
    advance_payout_id: Optional[str] = None
    reconciled: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Payout:
    payout_id: str
    user_id: str
    payout_type: PayoutType
    amount: float
    status: PayoutStatus
    sale_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
