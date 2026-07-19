from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from src.models.entities import Payout, Sale, SaleStatus, User, generate_id


class Database:
    """In-memory persistence layer simulating relational tables."""

    def __init__(self) -> None:
        self.users: Dict[str, User] = {}
        self.sales: Dict[str, Sale] = {}
        self.payouts: Dict[str, Payout] = {}

    def get_or_create_user(self, user_id: str) -> User:
        if user_id not in self.users:
            self.users[user_id] = User(user_id=user_id)
        return self.users[user_id]

    def create_sale(self, user_id: str, brand: str, earning: float) -> Sale:
        self.get_or_create_user(user_id)
        sale = Sale(
            sale_id=generate_id("sale"),
            user_id=user_id,
            brand=brand,
            status=SaleStatus.PENDING,
            earning=earning,
        )
        self.sales[sale.sale_id] = sale
        return sale

    def get_sale(self, sale_id: str) -> Optional[Sale]:
        return self.sales.get(sale_id)

    def list_sales(self, user_id: Optional[str] = None) -> List[Sale]:
        sales = list(self.sales.values())
        if user_id:
            sales = [sale for sale in sales if sale.user_id == user_id]
        return sorted(sales, key=lambda sale: sale.created_at)

    def list_pending_sales_without_advance(self, user_id: Optional[str] = None) -> List[Sale]:
        return [
            sale
            for sale in self.list_sales(user_id=user_id)
            if sale.status == SaleStatus.PENDING and sale.advance_paid == 0
        ]

    def list_reconciled_sales(self, user_id: str) -> List[Sale]:
        return [sale for sale in self.list_sales(user_id=user_id) if sale.reconciled]

    def list_unreconciled_non_pending_sales(self, user_id: str) -> List[Sale]:
        return [
            sale
            for sale in self.list_sales(user_id=user_id)
            if not sale.reconciled and sale.status != SaleStatus.PENDING
        ]

    def save_sale(self, sale: Sale) -> Sale:
        self.sales[sale.sale_id] = sale
        return sale

    def save_user(self, user: User) -> User:
        self.users[user.user_id] = user
        return user

    def save_payout(self, payout: Payout) -> Payout:
        payout.updated_at = datetime.utcnow()
        self.payouts[payout.payout_id] = payout
        return payout

    def get_payout(self, payout_id: str) -> Optional[Payout]:
        return self.payouts.get(payout_id)

    def list_payouts(self, user_id: Optional[str] = None) -> List[Payout]:
        payouts = list(self.payouts.values())
        if user_id:
            payouts = [payout for payout in payouts if payout.user_id == user_id]
        return sorted(payouts, key=lambda payout: payout.created_at, reverse=True)
