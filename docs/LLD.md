# Low-Level Design (LLD) — User Payout Management System

## 1. Overview

This system manages affiliate sale payouts for users. Sales start as **pending**, users receive **10% advance payouts**, administrators **reconcile** sales to approved/rejected, and the system computes **final payouts** while enforcing **24-hour withdrawal limits** and **failed payout recovery**.

## 2. Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────────┐
│  REST API   │────▶│  Service Layer   │────▶│  Repository (DB)    │
│  (FastAPI)  │     │  Business Logic  │     │  Users/Sales/Payouts│
└─────────────┘     └──────────────────┘     └─────────────────────┘
```

### Components

| Layer | Responsibility |
|-------|----------------|
| API | HTTP endpoints, request validation, error mapping |
| Services | Business rules for advance, reconciliation, withdrawal, recovery |
| Repository | Persistence and queries |
| Models | Entities and DTO schemas |

## 3. Database Schema

### users

| Column | Type | Description |
|--------|------|-------------|
| user_id | string (PK) | Unique user identifier |
| withdrawable_balance | decimal | Amount user can withdraw |
| last_withdrawal_at | datetime | Timestamp of last successful withdrawal |

### sales

| Column | Type | Description |
|--------|------|-------------|
| sale_id | string (PK) | Unique sale identifier |
| user_id | string (FK) | Owner of the sale |
| brand | string | Affiliate brand (`brand_1`, `brand_2`, `brand_3`) |
| status | enum | `pending`, `approved`, `rejected` |
| earning | decimal | Sale earning amount |
| advance_paid | decimal | Advance already transferred (default 0) |
| advance_payout_id | string (FK) | Linked advance payout record |
| reconciled | boolean | Whether final payout was processed |
| created_at | datetime | Creation timestamp |

**Indexes:** `(user_id, status)`, `(user_id, reconciled)`, unique constraint on advance per sale via `advance_paid > 0`.

### payouts

| Column | Type | Description |
|--------|------|-------------|
| payout_id | string (PK) | Unique payout identifier |
| user_id | string (FK) | Recipient user |
| payout_type | enum | `advance`, `final`, `withdrawal` |
| amount | decimal | Payout amount |
| status | enum | `pending`, `success`, `failed`, `cancelled`, `rejected` |
| sale_id | string (FK, nullable) | Related sale for advance payouts |
| created_at | datetime | Creation timestamp |
| updated_at | datetime | Last update timestamp |

**Indexes:** `(user_id, payout_type)`, `(user_id, created_at)`.

### Relationships

- `users` 1 ── * `sales`
- `users` 1 ── * `payouts`
- `sales` 1 ── 0..1 `payouts` (advance payout)

## 4. Class Design

```
Database
├── get_or_create_user()
├── create_sale()
├── list_pending_sales_without_advance()
└── save_payout()

AdvancePayoutService
└── run_advance_payout_job()

ReconciliationService
├── reconcile_sale()
└── calculate_final_payout()

WithdrawalService
└── withdraw()

PayoutRecoveryService
├── recover_failed_payout()
└── mark_payout_failed()
```

## 5. API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/sales` | Create a pending sale |
| GET | `/sales` | List sales (optional `user_id` filter) |
| GET | `/sales/{sale_id}` | Get sale details |
| POST | `/jobs/advance-payout` | Run advance payout job |
| PATCH | `/sales/{sale_id}/reconcile` | Admin reconciles sale status |
| POST | `/users/{user_id}/final-payout` | Calculate and credit final payout |
| GET | `/users/{user_id}/balance` | Get withdrawable balance |
| POST | `/users/{user_id}/withdraw` | Withdraw funds |
| GET | `/users/{user_id}/payouts` | List payout history |
| POST | `/payouts/{payout_id}/recover` | Recover failed payout |

## 6. Workflows

### 6.1 Advance Payout Job

1. Query pending sales where `advance_paid = 0`.
2. For each sale, compute `advance = earning × 10%`.
3. Create advance payout record with status `success`.
4. Update sale: `advance_paid`, `advance_payout_id`.
5. Credit user's `withdrawable_balance`.
6. Re-running the job skips sales with `advance_paid > 0` (idempotent).

### 6.2 Reconciliation & Final Payout

**Admin step:** Update sale status to `approved` or `rejected`.

**Final payout calculation:**

| Sale Status | Formula |
|-------------|---------|
| Approved | `earning - advance_paid` |
| Rejected | `-advance_paid` |

Sum all adjustments and credit/debit user's withdrawable balance. Mark sales as `reconciled = true`.

**Assignment example:**

| Sale | Earning | Advance | Adjustment |
|------|---------|---------|------------|
| Rejected | 40 | 4 | -4 |
| Approved | 40 | 4 | +36 |
| Approved | 40 | 4 | +36 |
| **Total** | | | **68** |

### 6.3 Withdrawal

1. Validate amount > 0 and sufficient balance.
2. Enforce 24-hour cooldown since `last_withdrawal_at`.
3. Deduct balance and create withdrawal payout.

### 6.4 Failed Payout Recovery

When a payout transfer fails (`failed`, `cancelled`, `rejected`):

1. Credit payout amount back to `withdrawable_balance`.
2. Mark payout recovered so user can withdraw again.

## 7. Edge Cases & Failure Scenarios

| Scenario | Handling |
|----------|----------|
| Advance job runs twice | Idempotent via `advance_paid` flag |
| Reconcile already reconciled sale | Rejected with validation error |
| Reconcile to pending | Rejected — must be approved/rejected |
| Final payout with no unreconciled sales | Validation error |
| Withdraw within 24 hours | HTTP 429 with cooldown message |
| Insufficient balance | Validation error |
| Recover non-failed payout | Validation error |
| Rejected sale after advance | Negative adjustment reduces balance |
| Concurrent advance job (production) | Use DB transaction + row lock on sale |

## 8. Design Decisions & Trade-offs

### In-memory repository vs SQL database

**Choice:** In-memory store for assignment simplicity.

**Trade-off:** Easy to run and test locally; production would use PostgreSQL with ACID transactions and row-level locking for idempotent jobs.

### Per-sale advance tracking

**Choice:** Store `advance_paid` on each sale.

**Trade-off:** Makes final payout calculation straightforward and prevents duplicate advances without complex joins.

### Immediate balance crediting

**Choice:** Advance and final payouts credit `withdrawable_balance` immediately on success.

**Trade-off:** Simplifies withdrawal flow; production may separate "pending transfer" vs "available balance" for payment gateway states.

### 24-hour withdrawal cooldown on user entity

**Choice:** Track `last_withdrawal_at` on user record.

**Trade-off:** Simple and fast; alternative is querying payout history (more accurate if withdrawals can fail asynchronously).

### Service-oriented layering

**Choice:** Separate services per domain concern.

**Trade-off:** More files but clearer testing, easier to extend (e.g., add notification service after payout).

## 9. Production Enhancements

- PostgreSQL with migrations (Alembic)
- Idempotent job execution with distributed locks (Redis)
- Payment gateway integration with webhook callbacks
- Audit log table for all balance changes
- Admin authentication and role-based access
- Event-driven architecture (Kafka) for async payout processing
- Observability: structured logging, metrics, tracing
