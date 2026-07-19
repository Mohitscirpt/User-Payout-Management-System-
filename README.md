# User Payout Management System

A complete **Low-Level Design (LLD)** and **working Python implementation** for managing affiliate sale payouts — built for the SDE Intern Assignment.

## Features

- **Advance Payout (10%)** — Automatic 10% advance on all eligible pending sales
- **Idempotent Jobs** — Advance payout job never pays the same sale twice
- **Admin Reconciliation** — Update sales to `approved` or `rejected`
- **Final Payout Calculation** — Remaining earnings minus advance (approved) or clawback (rejected)
- **24-Hour Withdrawal Cooldown** — One withdrawal per user every 24 hours
- **Failed Payout Recovery** — Credit failed/cancelled/rejected payouts back to balance

## Tech Stack

- **Python 3.10+**
- **FastAPI** — REST API
- **Pydantic** — Request/response validation
- **Pytest** — Unit tests

## Project Structure

```
user-payout-system/
├── docs/
│   └── LLD.md                 # Full low-level design document
├── src/
│   ├── api/main.py            # FastAPI endpoints
│   ├── models/                # Entities and schemas
│   ├── repository/            # In-memory database layer
│   ├── services/              # Business logic
│   └── exceptions.py          # Domain exceptions
├── tests/
│   └── test_payout_system.py  # Comprehensive tests
├── run_example.py             # Assignment example demo
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Install dependencies

```bash
cd user-payout-system
pip install -r requirements.txt
```

### 2. Run the assignment example

```bash
python run_example.py
```

Expected output includes:
- Total pending earnings: Rs.120
- Advance payout: Rs.12
- Final payout: Rs.68
- Total withdrawable balance: Rs.80

### 3. Run tests

```bash
pytest -v
```

### 4. Start the API server

```bash
uvicorn src.api.main:app --reload
```

Open API docs at: http://127.0.0.1:8000/docs

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sales` | Create pending sale |
| POST | `/jobs/advance-payout` | Run advance payout job |
| PATCH | `/sales/{sale_id}/reconcile` | Reconcile sale status |
| POST | `/users/{user_id}/final-payout` | Calculate final payout |
| GET | `/users/{user_id}/balance` | Get withdrawable balance |
| POST | `/users/{user_id}/withdraw` | Withdraw funds |
| POST | `/payouts/{payout_id}/recover` | Recover failed payout |

See [docs/LLD.md](docs/LLD.md) for full API and design details.

## Example API Flow

```bash
# Create sale
curl -X POST http://127.0.0.1:8000/sales \
  -H "Content-Type: application/json" \
  -d '{"user_id":"john_doe","brand":"brand_1","earning":40}'

# Run advance payout
curl -X POST "http://127.0.0.1:8000/jobs/advance-payout?user_id=john_doe"

# Reconcile sale
curl -X PATCH http://127.0.0.1:8000/sales/{sale_id}/reconcile \
  -H "Content-Type: application/json" \
  -d '{"status":"approved"}'

# Calculate final payout
curl -X POST http://127.0.0.1:8000/users/john_doe/final-payout

# Check balance
curl http://127.0.0.1:8000/users/john_doe/balance

# Withdraw
curl -X POST http://127.0.0.1:8000/users/john_doe/withdraw \
  -H "Content-Type: application/json" \
  -d '{"amount":20}'
```

## Business Rules Summary

### Advance Payout
- 10% of earning for each pending sale
- Paid once per sale, even if job runs multiple times

### Final Payout (after reconciliation)
| Status | Calculation |
|--------|-------------|
| Approved | `earning - advance_paid` |
| Rejected | `-advance_paid` |

### Withdrawal
- Max one withdrawal every 24 hours per user

### Failed Payout Recovery
- Failed/cancelled/rejected payouts are credited back to withdrawable balance

## Deliverables Checklist

- [x] Low-Level Design (LLD) — `docs/LLD.md`
- [x] Database schema with relationships — `docs/LLD.md`
- [x] Class design — `src/services/`, `src/models/`
- [x] API endpoints — `src/api/main.py`
- [x] Edge cases & failure handling — `src/exceptions.py`, tests
- [x] Working implementation — Python + FastAPI
- [x] Design decisions & trade-offs — `docs/LLD.md`

## Author

SDE Intern Assignment Submission
