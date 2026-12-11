# FMCG Route-to-Market (RTM) API

A production-style backend for an FMCG distributor's field sales operation. It
serves a sales representative's **daily beat plan**, validates **geofenced store
check-ins**, and captures **secondary orders** with stock, credit-limit, and
concurrency guarantees.

Built with **Python 3.12 · FastAPI · PostgreSQL · SQLAlchemy 2.0 · Alembic ·
Pydantic · Pytest · psycopg 3**.

---

## Table of contents

1. [Quick start](#quick-start)
2. [Project structure](#project-structure)
3. [Architecture and OOP design](#architecture-and-oop-design)
4. [Database design](#database-design)
5. [Configuration](#configuration)
6. [Dependencies and justifications](#dependencies-and-justifications)
7. [Migrations and seed data](#migrations-and-seed-data)
8. [Running the API](#running-the-api)
9. [API reference](#api-reference)
10. [Transactions, locking and concurrency](#transactions-locking-and-concurrency)
11. [Query efficiency (no N+1)](#query-efficiency-no-n1)
12. [Error handling](#error-handling)
13. [Testing](#testing)
14. [Assumptions and limitations](#assumptions-and-limitations)

---

## Quick start

### Prerequisites

- **Python 3.12**
- **Docker Desktop** with Docker Compose (for PostgreSQL)
- **Git**

The repository uses [`uv`](https://docs.astral.sh/uv/) for reproducible Python
environments. It can install Python 3.12 itself.

### 1. Install dependencies

```powershell
uv python install 3.12
uv sync
```

If you prefer plain `venv`/`pip`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

### 2. Configure the environment

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace every placeholder password. `.env` is git-ignored and
never committed.

### 3. Start PostgreSQL

```powershell
docker compose up -d --wait db
docker compose ps
```

Compose creates two databases on first initialisation:

- `fmcg_rtm` — development
- `fmcg_rtm_test` — isolated automated-test database

The database uses a named volume (`fmcg_rtm_pgdata`) so data survives container
restarts. The healthcheck uses `pg_isready`.

### 4. Create/seed the schema and start the API

```powershell
uv run python seed.py
uv run uvicorn app.main:app --reload --port 8000
```

`seed.py` applies Alembic migrations automatically and is idempotent, so the
single command is enough on a new database.

Open **<http://localhost:8000/docs>** for Swagger UI and
**<http://localhost:8000/health>** for the health probe.

### 5. Run tests

```powershell
uv run pytest -v
```

> The test suite uses `TEST_DATABASE_URL`, refuses to run against the
> development database, applies the real migrations, and truncates tables
> between tests.
>
> If you created the Postgres volume before the test-database init script was
> added, create the test database once:
> `docker compose exec db createdb -U fmcg_user fmcg_rtm_test`

---

## Project structure

```
fmcg-rtm-api/
├── alembic/
│   ├── env.py
│   └── versions/0001_initial_schema.py
├── app/
│   ├── main.py                     # FastAPI app, docs metadata, router wiring
│   ├── api/
│   │   ├── deps.py                 # dependency providers
│   │   ├── errors.py               # central error handlers
│   │   ├── responses.py            # reusable OpenAPI error responses
│   │   ├── router.py               # /api/v1 router
│   │   └── routes/                 # thin controllers
│   │       ├── health.py
│   │       ├── orders.py
│   │       ├── reps.py
│   │       └── visits.py
│   ├── core/
│   │   ├── config.py               # pydantic-settings configuration
│   │   └── exceptions.py           # ApiError + stable error codes
│   ├── db/
│   │   ├── base.py                 # DeclarativeBase
│   │   └── session.py              # engine, SessionLocal, get_db
│   ├── models/                     # 8 SQLAlchemy entities
│   │   ├── distributor.py
│   │   ├── sales_rep.py
│   │   ├── beat.py
│   │   ├── outlet.py
│   │   ├── product.py
│   │   ├── visit.py
│   │   ├── order.py
│   │   └── enums.py
│   ├── repositories/               # all SQL lives here
│   │   ├── beat.py
│   │   ├── order.py
│   │   ├── outlet.py
│   │   ├── product.py
│   │   ├── sales_rep.py
│   │   └── visit.py
│   ├── schemas/                    # Pydantic request/response models
│   │   ├── beat_plan.py
│   │   ├── common.py
│   │   ├── order.py
│   │   └── visit.py
│   ├── services/                   # business logic
│   │   ├── beat_planner.py         # BeatPlannerService
│   │   ├── geofence.py             # GeofenceValidator
│   │   ├── order_service.py        # OrderService
│   │   └── visit_service.py        # VisitService
│   └── utils/helpers.py            # Haversine, timezone, IDs, money
├── docker/
│   └── init-test-db.sql
├── tests/
│   ├── conftest.py
│   ├── factories.py
│   ├── unit/test_haversine.py
│   └── integration/...             # beat plan, check-in, orders, concurrency
├── docker-compose.yml
├── alembic.ini
├── seed.py
├── pyproject.toml
├── .env.example
└── README.md
```

No application logic lives in route handlers, and the project is not a single
module.

---

## Architecture and OOP design

The request flow is:

```
HTTP route (thin controller)
        ↓
Service (business rules, transaction boundary)
        ↓
Repository (SQL / data access)
        ↓
SQLAlchemy model → PostgreSQL
```

### `BeatPlannerService`

- Verifies the rep exists (404 otherwise).
- Derives the weekday from the requested date.
- Loads the rep's beat and outlets without N+1 queries.
- Loads same-day visits in one batched query.
- Computes Haversine distance for each outlet when an origin is supplied.
- Sorts nearest-to-farthest (deterministic tie-break by outlet id).
- Returns `null` distance values when no origin is supplied.

### `GeofenceValidator`

- Encapsulates the 500-metre rule (configurable via `GEOFENCE_RADIUS_METERS`).
- Delegates the math to an independently tested Haversine function.
- Raises `400 GEOFENCE_VIOLATION` with distance details when outside the radius.

### `VisitService`

- Validates rep, outlet, and the rep-outlet assignment through the outlet's beat.
- Rejects unassigned reps with `403 REP_NOT_ASSIGNED_TO_OUTLET`.
- Persists a `Visit` with the submitted position, computed distance, and a UTC
  `checked_in_at` timestamp.

### `OrderService`

- Owns one explicit database transaction (`with session.begin()`).
- Validates check-in, assignment, SKU existence, stock, and credit **before**
  changing anything.
- Locks rows in a fixed order (outlet first, then products by SKU) to prevent
  overselling and deadlocks.
- Inserts the order and items, deducts stock, increases the outlet due, and sets
  `CONFIRMED` atomically.

### Repositories

Every repository receives a `Session` and exposes intent-revealing methods
(`get_for_rep_and_day`, `lock_by_skus`, `exists_for_window`, ...). Services do
not write SQL, and routes do not touch repositories.

### Step-by-step implementation approach

1. **Configuration and persistence foundation** — settings, engine/session
   management, and stable domain error types.
2. **Schema** — eight SQLAlchemy models and one Alembic migration; primary keys,
   foreign keys, unique constraints, checks, and indexes live in the database.
3. **Data access** — repositories for each aggregate, including batched reads
   and locking queries, so services never contain SQL.
4. **Domain services** — `BeatPlannerService`, `GeofenceValidator`,
   `VisitService`, and `OrderService`.
5. **HTTP layer** — thin versioned routes, dependency injection, OpenAPI
   metadata, and central error handlers.
6. **Seed data** — one idempotent command that applies migrations and inserts
   the required demo data.
7. **Tests** — unit tests for the Haversine math and PostgreSQL integration
   tests for every endpoint, rollback path, and the concurrency guarantee.

---

## Database design

### Entities and relationships

| Entity | Key columns | Relationships |
|---|---|---|
| `Distributor` | `id`, `name`, `region_code` | 1 → N sales reps, 1 → N products |
| `SalesRep` | `id`, `name`, `phone`, `distributor_id` | N → 1 distributor, 1 → N beats, visits, orders |
| `Beat` | `id`, `name`, `sales_rep_id`, `day_of_week` | N → 1 rep, 1 → N outlets; unique `(sales_rep_id, day_of_week)` |
| `Outlet` | `id`, `name`, `beat_id`, `lat`, `lng`, `credit_limit`, `current_due` | N → 1 beat, 1 → N visits, orders |
| `Product` | `id`, `distributor_id`, `sku_code`, `name`, `unit_price`, `stock_qty` | N → 1 distributor, 1 → N order items; unique `(distributor_id, sku_code)` |
| `Visit` | `id`, `sales_rep_id`, `outlet_id`, `lat`, `lng`, `distance_meters`, `checked_in_at` | N → 1 rep, N → 1 outlet |
| `Order` | `id`, `outlet_id`, `sales_rep_id`, `status`, `total_amount`, `created_at` | N → 1 outlet, N → 1 rep, 1 → N items |
| `OrderItem` | `id`, `order_id`, `product_id`, `sku_code`, `qty`, `unit_price` | N → 1 order, N → 1 product; unique `(order_id, sku_code)` |

### Schema decisions

- **String primary keys with prefixes** (`dist_1`, `rep_1`, `out_1`,
  `order_<uuid>`). They match the assignment's examples, make seed data
  deterministic and readable, and keep API payloads stable. Generated records
  use a UUID suffix to avoid collisions.
- **Product stock is distributor-level**, as required. The distributor for an
  order is derived from the rep, so stock is always checked against the correct
  catalogue.
- **`UNIQUE(distributor_id, sku_code)`** enforces SKU uniqueness within a
  distributor while allowing two distributors to use the same code.
- **One beat per rep per weekday** (`UNIQUE(sales_rep_id, day_of_week)`). This
  removes ambiguity from "the beat assigned to that rep on that day".
- **Money uses `NUMERIC(12,2)` / `NUMERIC(14,2)`**, never floating point.
  Python calculations use `Decimal` and quantize to two decimal places.
- **Coordinates use `NUMERIC(9,6)`** (roughly 11 cm resolution) with database
  check constraints for valid latitude/longitude ranges.
- **Timestamps use `TIMESTAMPTZ`** and are written in UTC (`datetime.now(UTC)`).
  Business-day boundaries are converted from the configured timezone
  (`Asia/Kolkata` by default), so "today" means the distributor's local day.
- **`OrderItem` stores a price/SKU snapshot** in addition to `product_id`. The
  FK preserves referential integrity; the snapshot preserves what was actually
  sold if a product price later changes.
- **`NOT NULL`, FKs, unique constraints, and check constraints** are all
  enforced in the database and created by Alembic, not `create_all()`.
- **Indexes** cover common filters:
  - `sales_reps(distributor_id)`
  - `outlets(beat_id)`
  - `products(distributor_id, sku_code)` via the unique constraint
  - `visits(sales_rep_id, outlet_id, checked_in_at)`
  - `visits(sales_rep_id, checked_in_at)`
  - `orders(outlet_id)`, `orders(sales_rep_id)`
  - `distributors(region_code)`

Rejected orders are returned as API errors and are not stored. The
`OrderStatus.REJECTED` value exists for future audit workflows, but this
implementation only persists accepted (`CONFIRMED`) orders. See
[Assumptions and limitations](#assumptions-and-limitations).

---

## Configuration

All settings come from environment variables (optionally via `.env`).

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | yes | — | SQLAlchemy URL, e.g. `postgresql+psycopg://user:pass@localhost:5432/fmcg_rtm` |
| `TEST_DATABASE_URL` | for tests | — | Separate test database |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Docker | — | Used by Compose to initialise Postgres |
| `ENVIRONMENT` | no | `development` | Environment label |
| `DEBUG` | no | `false` | Verbose app logging |
| `DATABASE_ECHO` | no | `false` | Echo SQL (development only) |
| `BUSINESS_TIMEZONE` | no | `Asia/Kolkata` | Timezone used for "today" and daily visit windows |
| `GEOFENCE_RADIUS_METERS` | no | `500` | Maximum allowed check-in distance |

No credentials are hard-coded. `.env` is ignored by Git.

---

## Dependencies and justifications

| Dependency | Role | Why it was chosen |
|---|---|---|
| **FastAPI** | HTTP framework | Typed routing, dependency injection, request validation integration, and generated Swagger/OpenAPI documentation with little boilerplate. |
| **SQLAlchemy 2.0** | ORM and SQL toolkit | Explicit transactions, `SELECT ... FOR UPDATE`, typed ORM models, and clean separation between repositories and services. |
| **Alembic** | Migrations | Versioned, repeatable schema creation; the schema is never created with `create_all()`. |
| **psycopg 3** (`psycopg[binary]`) | PostgreSQL driver | Modern PostgreSQL driver with SQLAlchemy 2 support and no separate client-library install. |
| **Pydantic v2** | Request/response validation | Enforces quantity bounds, coordinate ranges, and duplicate-SKU consolidation before services run. |
| **pydantic-settings** | Configuration | Environment-driven settings with validation; keeps credentials out of source files. |
| **Uvicorn** | ASGI server | Runs the FastAPI application locally and in deployment. |
| **Pytest** | Test runner | Clear fixtures and parametrisation for unit and integration tests. |
| **HTTPX** | Test client transport | Required by FastAPI/Starlette's `TestClient` for in-process HTTP tests. |
| **Ruff** | Lint/format (dev tool) | Fast, single-tool linting and formatting; invoked with `uvx`, so it is not a runtime dependency. |
| **PostgreSQL 16 (Docker image)** | Local database | Matches the target database and provides real transactions, row locks, and constraints for tests. |

Deliberately **not** installed: GIS/mapping libraries (the Haversine formula is
implemented directly), authentication/RBAC libraries (out of scope), background
queue clients (out of scope), and LLM SDKs (the optional `parse-note` endpoint is
not implemented).

---

## Migrations and seed data

### Migrations

```powershell
uv run alembic upgrade head       # apply all migrations
uv run alembic current            # show current revision
uv run alembic downgrade -1       # roll back one revision
uv run alembic history            # list revisions
```

Initial migration: `alembic/versions/0001_initial_schema.py`.
It creates all eight tables, constraints, and indexes.

### Seed

```powershell
uv run python seed.py
# or, with the venv activated:
python seed.py
```

The script:

- applies all pending migrations first;
- inserts **1 distributor**, **2 reps**, **2 beats** (Monday and Tuesday),
  **5 outlets** across the beats, and **5 products**;
- uses realistic Rohtak, Haryana coordinates and Indian FMCG SKUs (Tata Tea,
  Parle-G, Haldiram's, Surf Excel, Aashirvaad);
- is **idempotent**: existing rows are left untouched, so re-running never
  duplicates data or resets live stock/dues.

Seed IDs:

- Distributor: `dist_1`
- Reps: `rep_1`, `rep_2`
- Beats: `beat_101` (rep_1, Monday), `beat_102` (rep_2, Tuesday)
- Outlets: `out_1`–`out_5`
- Products: `SKU-TEA-500G`, `SKU-BISC-100G`, `SKU-SNACK-200G`,
  `SKU-HOME-1KG`, `SKU-ATTA-5KG`

---

## Running the API

```powershell
uv run uvicorn app.main:app --reload --port 8000
```

- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- OpenAPI JSON: <http://localhost:8000/openapi.json>
- Health: <http://localhost:8000/health>

`GET /health` executes `SELECT 1` against PostgreSQL. It returns `200` with
`{"status":"ok","database":"ok","version":"1.0.0"}` or `503` with an unhealthy
payload if the database is unreachable.

---

## API reference

All endpoints are under `/api/v1`. API/business errors use one envelope (the
health probe uses its own readiness payload, as shown above):

```json
{
  "error": "CREDIT_LIMIT_EXCEEDED",
  "message": "Order total (8500.00) plus current due (2500.00) exceeds outlet credit limit (10000.00).",
  "details": {
    "order_total": 8500.0,
    "current_due": 2500.0,
    "credit_limit": 10000.0
  }
}
```

`details` is optional. Validation errors put a list of field errors there.

### 1. Get daily beat plan

```
GET /api/v1/reps/{repId}/beat-plan?date=YYYY-MM-DD&lat={optional}&lng={optional}
```

- `date` is required.
- `lat` and `lng` must be supplied together; ranges are validated.
- Returns the rep's beat for that weekday, its outlets, credit exposure,
  coordinates, and `visited_today` for the requested business date.
- With coordinates, outlets are sorted nearest-to-farthest by Haversine
  distance. Without coordinates, distances are `null` and ordering is
  deterministic by outlet id.
- Missing rep → `404 REP_NOT_FOUND`.
- No beat scheduled → `200` with `"beat": null`.

Example request:

```bash
curl "http://localhost:8000/api/v1/reps/rep_1/beat-plan?date=2026-12-14&lat=28.7980&lng=76.1325"
```

Example response (`200`):

```json
{
  "date": "2026-12-14",
  "day_of_week": "MONDAY",
  "beat": {
    "id": "beat_101",
    "name": "North Market Route",
    "outlets": [
      {
        "id": "out_1",
        "name": "City Corner General Store",
        "lat": 28.7975,
        "lng": 76.1322,
        "distance_from_rep_meters": 62.81,
        "credit_limit": 10000.0,
        "current_due": 2500.0,
        "visited_today": false
      },
      {
        "id": "out_2",
        "name": "Krishna Kirana Store",
        "lat": 28.8021,
        "lng": 76.1378,
        "distance_from_rep_meters": 688.88,
        "credit_limit": 12000.0,
        "current_due": 1500.0,
        "visited_today": false
      }
    ]
  }
}
```

No beat scheduled:

```json
{
  "date": "2026-12-15",
  "day_of_week": "TUESDAY",
  "beat": null
}
```

Partial coordinates:

```json
{
  "error": "INVALID_COORDINATES",
  "message": "lat and lng must be supplied together."
}
```

### 2. Store check-in

```
POST /api/v1/visits/check-in
```

Validates rep and outlet existence, the rep↔outlet assignment through the
outlet's beat, and the geofence. A distance **≤ 500 m** is accepted; anything
greater is rejected with `400 GEOFENCE_VIOLATION`. Success returns `201`.

Request:

```json
{
  "sales_rep_id": "rep_1",
  "outlet_id": "out_1",
  "lat": 28.7980,
  "lng": 76.1325
}
```

Response (`201`):

```json
{
  "id": "visit_f7db3580337c4f1e8d25daa061035003",
  "sales_rep_id": "rep_1",
  "outlet_id": "out_1",
  "lat": 28.798,
  "lng": 76.1325,
  "distance_meters": 62.81,
  "checked_in_at": "2026-12-11T20:18:02.812195Z"
}
```

Out-of-range response (`400`):

```json
{
  "error": "GEOFENCE_VIOLATION",
  "message": "Check-in rejected: submitted position is 11397.5 m from the outlet; the allowed radius is 500.0 m.",
  "details": {
    "distance_meters": 11397.52,
    "allowed_radius_meters": 500.0
  }
}
```

cURL:

```bash
curl -X POST "http://localhost:8000/api/v1/visits/check-in" \
  -H "Content-Type: application/json" \
  -d "{\"sales_rep_id\":\"rep_1\",\"outlet_id\":\"out_1\",\"lat\":28.7980,\"lng\":76.1325}"
```

### 3. Capture secondary order

```
POST /api/v1/orders
```

Validations, in order:

1. Rep and outlet exist and the rep is assigned to the outlet.
2. A successful check-in exists at that outlet for the current business day.
3. Every SKU exists in the rep's distributor catalogue.
4. Every requested quantity is available; one shortage rejects the whole order.
5. `total + outlet.current_due ≤ outlet.credit_limit`.

Duplicate SKU lines are **consolidated** (summed) before validation. On success
the order, line items, stock deduction, and due increase commit in one
transaction. Response is `201 Created` with status `CONFIRMED`.

Request:

```json
{
  "sales_rep_id": "rep_1",
  "outlet_id": "out_1",
  "items": [
    { "sku_code": "SKU-TEA-500G", "qty": 10 },
    { "sku_code": "SKU-BISC-100G", "qty": 20 }
  ]
}
```

Response (`201`):

```json
{
  "id": "order_c9593223de9f416f822e359babff3381",
  "outlet_id": "out_1",
  "sales_rep_id": "rep_1",
  "status": "CONFIRMED",
  "total_amount": 3050.0,
  "created_at": "2026-12-11T20:18:02.833249Z",
  "items": [
    {
      "id": "item_f73ca8bffb6f4dfab417509d22c956cf",
      "sku_code": "SKU-TEA-500G",
      "qty": 10,
      "unit_price": 285.0
    },
    {
      "id": "item_5a0ade789c5b46daa211d657add637c4",
      "sku_code": "SKU-BISC-100G",
      "qty": 20,
      "unit_price": 10.0
    }
  ]
}
```

cURL:

```bash
curl -X POST "http://localhost:8000/api/v1/orders" \
  -H "Content-Type: application/json" \
  -d "{\"sales_rep_id\":\"rep_1\",\"outlet_id\":\"out_1\",\"items\":[{\"sku_code\":\"SKU-TEA-500G\",\"qty\":10},{\"sku_code\":\"SKU-BISC-100G\",\"qty\":20}]}"
```

Error examples:

```json
{ "error": "CHECK_IN_REQUIRED", "message": "A successful check-in at this outlet is required before placing an order today." }
```

```json
{
  "error": "INSUFFICIENT_STOCK",
  "message": "Insufficient stock: SKU-BISC-100G (requested 2000, available 500).",
  "details": {
    "items": [
      { "sku_code": "SKU-BISC-100G", "requested_qty": 2000, "available_qty": 500 }
    ]
  }
}
```

```json
{
  "error": "CREDIT_LIMIT_EXCEEDED",
  "message": "Order total (8500.00) plus current due (2500.00) exceeds outlet credit limit (10000.00).",
  "details": { "order_total": 8500.0, "current_due": 2500.0, "credit_limit": 10000.0 }
}
```

### Error codes

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `GEOFENCE_VIOLATION` | Submitted position is beyond the allowed radius |
| 400 | `CHECK_IN_REQUIRED` | No same-day check-in for the outlet |
| 400 | `INSUFFICIENT_STOCK` | At least one SKU has too little stock |
| 400 | `CREDIT_LIMIT_EXCEEDED` | Order would exceed the outlet's credit limit |
| 400 | `SKU_NOT_FOUND` | SKU not in the distributor's catalogue |
| 403 | `REP_NOT_ASSIGNED_TO_OUTLET` | Rep is not linked to the outlet through a beat |
| 404 | `REP_NOT_FOUND` / `OUTLET_NOT_FOUND` / `BEAT_NOT_FOUND` | Missing record |
| 409 | `DATABASE_CONFLICT` | Database integrity conflict |
| 422 | `VALIDATION_ERROR` / `INVALID_COORDINATES` | Malformed or out-of-range input |
| 500 | `DATABASE_ERROR` / `INTERNAL_ERROR` | Generic server/database failure |

No passwords, connection strings, SQL statements, or environment values are
included in error responses.

---

## Transactions, locking and concurrency

`OrderService.place_order()` runs inside exactly one transaction:

```python
with self._session.begin():
    # 1. read rep, lock outlet row
    # 2. validate assignment and same-day check-in
    # 3. lock all SKU rows in one ordered query
    # 4. validate stock and credit
    # 5. mutate stock, due, order, items
    # commit on exit
```

### Row-level locking

1. **Lock the outlet first**: `SELECT ... FROM outlets WHERE id = :id FOR UPDATE`.
   Concurrent orders for the same store queue here, so the second transaction
   sees the first transaction's committed `current_due` before applying its own
   credit check.
2. **Lock products second**, with a single `SELECT ... FOR UPDATE` filtered by
   distributor and SKU codes, ordered by `sku_code`. Every order uses the same
   lock order, which prevents deadlock cycles between concurrent orders that
   share SKUs.
3. PostgreSQL's `READ COMMITTED` isolation re-evaluates locked rows after a
   waiting transaction wakes, so stale stock/due values are never used.

### No mutations before validation

Stock quantities and `current_due` are only changed **after** all stock and
credit validations pass. If any validation raises `ApiError`, the transaction
context rolls back. Tests assert that rejected orders leave stock, dues, order
rows, and order-item rows untouched.

A concurrency test starts two threads that each order 6 units from a stock of
10. Exactly one succeeds; the other receives `INSUFFICIENT_STOCK`; final stock
is 4 and the due increases once.

---

## Query efficiency (no N+1)

- Beat plan:
  1. one query for the rep;
  2. one query for the beat plus `selectinload` for **all** its outlets;
  3. one batched query for all visited outlet ids on that date.
- Order:
  1. outlet row lock;
  2. one query for the beat;
  3. one `IN (...)` query that locks every requested SKU;
  4. one check-in existence query.
- No query runs inside a loop over outlets, products, or order items.

---

## Testing

```powershell
uv run pytest -v
```

Coverage includes:

- Haversine math (zero distance, 1° latitude, Delhi–Mumbai, symmetry).
- Geofence validator accept/reject, including the inclusive 500 m boundary
  (500.0 m accepted, 500.01 m rejected).
- Outlet nearest-to-farthest sorting, no-origin behaviour, missing rep,
  no-beat payload, invalid coordinates.
- Successful check-in, within-radius check-in, >500 m rejection, unassigned rep,
  missing records, invalid coordinates.
- Successful order, stock decrease, due increase, duplicate-SKU consolidation.
- Insufficient stock and credit-limit rejection with **no partial changes**.
- Missing same-day check-in and a check-in from the previous day.
- Unknown SKU, missing rep/outlet, unassigned rep.
- Concurrent order over-selling protection.
- Idempotent seed.
- Health endpoint.

**Observed result (local PostgreSQL integration run):**

```
36 passed, 1 warning
```

The warning is Starlette's upstream deprecation notice about `httpx` in
`TestClient`; it does not affect the application.

---

## Assumptions and limitations

- **No authentication/RBAC** — explicitly out of scope in the assignment.
- **One beat per rep per weekday** is enforced by a unique constraint. A rep
  needing two routes on one day would require a schema change.
- **`visited_today`** means "visited on the requested plan date", not
  necessarily the literal current date.
- **Check-ins are event records**; a rep may check in more than once per store
  per day. The order prerequisite only requires at least one same-day visit.
- **Rejected orders are not persisted.** All validation failures return an
  error envelope. `OrderStatus.REJECTED` is reserved for a future audit trail.
- **Currency** is assumed to be INR, but amounts are currency-agnostic decimals.
  No currency column or FX conversion is implemented.
- **Haversine with mean Earth radius (6,371 km)** is used. It is accurate enough
  for a 500 m geofence but is not a surveying-grade geodesic calculation.
- **No pagination/history endpoints** were requested; only the three required
  endpoints plus `/health` are implemented.
- **Bonus `parse-note` endpoint** (LLM extraction) is intentionally omitted to
  keep the dependency set minimal and avoid storing API keys.
- **Docker Compose** starts PostgreSQL only; the API runs on the host. This
  keeps local development fast and matches the assignment's "docker-compose for
  the database" guidance.
- The test suite requires a reachable PostgreSQL instance; it does not mock the
  database, so locking and real transaction rollback are genuinely exercised.
