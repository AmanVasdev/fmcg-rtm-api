# Final Independent Audit — FMCG Route-to-Market API

**Audit date:** 2026-12-12  
**Repository:** <https://github.com/AmanVasdev/fmcg-rtm-api>  
**Branch:** `main`  
**Audited baseline:** `7fae51d` (`docs: document setup, architecture, API usage and design decisions`)  
**Audit result:** PASS — no functional defects found. Two documentation/test-coverage
gaps were fixed; Docker Compose runtime verification remains environment-blocked
because Docker is not installed on the audit machine.

---

## 1. Audit method and environment

The audit inspected the repository as-is rather than rebuilding it:

- Read the assignment PDF (`v1Take_Home_Assignment.pdf`) end to end.
- Inspected all eight SQLAlchemy models, the Alembic migration, all route
  modules, all service classes, repositories, schemas, seed script, tests,
  Docker Compose file, environment example, and README.
- Ran the real PostgreSQL test suite, Ruff, Alembic's schema check, the seed
  script, and a live Uvicorn smoke test.
- Checked tracked files and Git history for committed secrets.
- Verified the local `main` tip against `origin/main`.

**Environment:** Windows, Python 3.12.14, PostgreSQL 19 running locally on port
`55432`, `uv` for dependency management. Docker is **not installed**, so the
Compose stack was validated as YAML only and was not started.

---

## 2. Requirement-by-requirement matrix

| # | Assignment requirement | Actual implementation | Verification | Result |
|---|---|---|---|---|
| 1 | Any backend stack with PostgreSQL | FastAPI + PostgreSQL + SQLAlchemy 2.0 + psycopg 3 | `pyproject.toml`, application runs against real PostgreSQL | PASS |
| 2 | Build schema and seed from scratch | Hand-written ORM models, Alembic migration, `seed.py` | Migration applies; `alembic check` reports no drift | PASS |
| 3 | OOP domain services: `BeatPlannerService`, `OrderService`, `GeofenceValidator`, repository/data-access layer | `app/services/`, `app/repositories/` | All four requested concepts present; routes are thin | PASS |
| 4 | Clean separation of concerns and reusable methods | Route → service → repository → SQLAlchemy model | Code inspection; no SQL in routes or services | PASS |
| 5 | Eight core entities with required fields | `app/models/` — `Distributor`, `SalesRep`, `Beat`, `Outlet`, `Product`, `Visit`, `Order`, `OrderItem` | Field-by-field comparison with the PDF | PASS |
| 6 | Primary keys, foreign keys, unique constraints, `NOT NULL` via migration | `alembic/versions/0001_initial_schema.py` | Constraint inspection; `alembic check` clean | PASS |
| 7 | Explicit order transaction | `OrderService.place_order()` uses `with self._session.begin()` | Code inspection; rollback tests pass | PASS |
| 8 | Avoid N+1 queries; filter at database level | Batched `selectinload`, single `IN (...)` product lock, batched visit query | Query review and tests | PASS |
| 9 | Implement Haversine manually, no GIS library | `app/utils/helpers.py::haversine_meters` | Unit tests and live API output | PASS |
| 10 | Seed: 1 distributor, 2 reps, 2 beats on different days, 5 outlets, 5 products; one command | `seed.py` | Ran twice; counts remain `1/2/2/5/5` | PASS |
| 11 | Beat plan endpoint with weekday lookup, outlets, credit, coordinates, `visited_today`, distance sorting, 404 for missing rep, empty beat otherwise | `app/api/routes/reps.py`, `app/services/beat_planner.py` | Integration tests and live HTTP call | PASS |
| 12 | Check-in endpoint: Haversine, reject `> 500 m` with 400, accept `<= 500 m` with 201, save visit | `app/api/routes/visits.py`, `app/services/visit_service.py`, `app/services/geofence.py` | Integration tests plus exact-boundary unit tests | PASS |
| 13 | Order endpoint: same-day check-in, stock, credit limit, atomic order/items/stock/due | `app/api/routes/orders.py`, `app/services/order_service.py` | Integration tests, rollback tests, concurrency test | PASS |
| 14 | At least 5 automated tests covering the four named scenarios | `tests/` | 36 tests pass against real PostgreSQL | PASS |
| 15 | Incremental commits, not one giant commit | Git history | Initial commit preserved, followed by focused commits | PASS |
| 16 | Easy local setup: Compose or clear instructions | `docker-compose.yml`, `docker/init-test-db.sql`, README | YAML parsed; Compose **not started** because Docker is absent | PASS (instructions) / UNVERIFIED (runtime) |
| 17 | README: setup, OOP architecture, key decisions, dependency justifications, sample requests | `README.md` | Reviewed; dependency rationale and step-by-step section added by this audit | PASS |
| 18 | No `.env`, API keys, passwords, or secrets committed | `.gitignore`, `.env.example`, Git history | No `.env` in history; only placeholder example tracked | PASS |
| 19 | Out-of-scope areas not built | No frontend, auth/JWT, RBAC, or background jobs | Repository review | PASS |
| 20 | Optional `parse-note` bonus | Not implemented | Explicitly documented as omitted; optional by assignment | N/A |

---

## 3. Detailed verification

### 3.1 Eight SQLAlchemy models and the migration

Models inspected:

- `app/models/distributor.py`
- `app/models/sales_rep.py`
- `app/models/beat.py`
- `app/models/outlet.py`
- `app/models/product.py`
- `app/models/visit.py`
- `app/models/order.py` (`Order` and `OrderItem`)
- `app/models/enums.py`

Every required field from the assignment is present. Additional fields
(`Product.distributor_id`, `OrderItem.product_id`) support the required
distributor-level stock model and referential integrity.

The migration `alembic/versions/0001_initial_schema.py` creates all eight tables
with:

- primary keys on every table;
- foreign keys with `RESTRICT` or `CASCADE` as appropriate;
- `NOT NULL` on all required columns;
- `UNIQUE(distributor_id, sku_code)` for product SKUs;
- `UNIQUE(sales_rep_id, day_of_week)` for one beat per rep per weekday;
- `UNIQUE(order_id, sku_code)` for order lines;
- check constraints for coordinate ranges, non-negative money/stock, and
  positive order quantities;
- indexes for the common lookup paths.

`uv run alembic check` returned “No new upgrade operations detected.” This
confirms the migration matches the ORM metadata.

### 3.2 API routes

All route handlers are thin and delegate business logic:

| Endpoint | File | Behaviour |
|---|---|---|
| `GET /api/v1/reps/{rep_id}/beat-plan` | `app/api/routes/reps.py` | Parses `date`, optional `lat`/`lng`, calls `BeatPlannerService`; returns 200 or 404 |
| `POST /api/v1/visits/check-in` | `app/api/routes/visits.py` | Validates request, injects `GeofenceValidator`, calls `VisitService`; returns 201 or 400/403/404/422 |
| `POST /api/v1/orders` | `app/api/routes/orders.py` | Validates request, calls `OrderService`; returns 201 or 400/403/404/409/422 |
| `GET /health` | `app/api/routes/health.py` | Executes `SELECT 1`; returns readiness payload or 503 |

`app/api/router.py` mounts the three business routes under `/api/v1`.
`app/main.py` enables Swagger at `/docs`, ReDoc at `/redoc`, and OpenAPI at
`/openapi.json`. Central handlers in `app/api/errors.py` produce the consistent
`{"error", "message", "details"}` envelope.

### 3.3 Services and repositories

- **`BeatPlannerService`** (`app/services/beat_planner.py`)
  - Validates the optional origin pair.
  - Returns 404 for a missing rep.
  - Converts the date to a weekday.
  - Returns `{"beat": null}` when no beat is scheduled.
  - Loads the beat with `selectinload(Beat.outlets)`.
  - Loads same-day visits in one batched query.
  - Computes Haversine distance and sorts nearest-to-farthest with a stable
    outlet-id tie-break.

- **`GeofenceValidator`** (`app/services/geofence.py`)
  - Owns the radius rule.
  - Delegates distance math to the hand-written Haversine function.
  - Raises `400 GEOFENCE_VIOLATION` with distance details when outside.

- **`VisitService`** (`app/services/visit_service.py`)
  - Validates rep, outlet, and rep-to-outlet assignment through the beat.
  - Rejects unassigned reps with `403 REP_NOT_ASSIGNED_TO_OUTLET`.
  - Persists the submitted position, computed distance, and UTC timestamp.

- **`OrderService`** (`app/services/order_service.py`)
  - Runs in one explicit transaction.
  - Validates rep, outlet, beat assignment, same-day check-in, SKU existence,
    stock, and credit before any mutation.
  - Consolidates duplicate SKU lines in the request schema.
  - Locks the outlet and then all product rows in a fixed order.
  - Creates the order/items, deducts stock, and increases the outlet due
    atomically.

Repositories in `app/repositories/` contain the SQL and are injected with a
`Session`; services do not issue SQL directly, and routes do not touch
repositories.

### 3.4 Haversine calculation and the 500-metre boundary

`app/utils/helpers.py::haversine_meters` implements the Haversine formula with
the mean Earth radius (6,371 km), no GIS dependency. It clamps the intermediate
value to `[0, 1]` to guard against floating-point drift before `asin(sqrt(a))`.

`GeofenceValidator.validate` rejects only when `distance > radius`. This matches
the assignment's rule exactly:

- `distance <= 500 m` → accepted;
- `distance > 500 m` → rejected with 400.

Verification evidence:

- Existing integration tests cover a ~0 m check-in, a ~167 m check-in, and a
  ~1,112 m rejection.
- This audit added two unit tests: a fixed distance of exactly `500.0 m` is
  accepted, and `500.01 m` raises `GEOFENCE_VIOLATION`.
- A one-off calculation for a point approximately 500 m north produced
  `499.99999999999994`, which was accepted; a point slightly farther raised the
  expected error.

### 3.5 Order transaction and PostgreSQL row locking

`OrderService.place_order()` uses `with self._session.begin()`. Lock order:

1. Lock the outlet row with `SELECT ... FOR UPDATE`
   (`app/repositories/outlet.py`).
2. Lock all requested product rows in one query, ordered by `sku_code`, with
   `FOR UPDATE` (`app/repositories/product.py`).

The outlet lock serialises concurrent credit checks for the same store. The
deterministic product lock order prevents deadlock cycles between orders that
share SKUs. Under PostgreSQL `READ COMMITTED`, a waiting `FOR UPDATE` sees the
latest committed row after the wait, so stale stock or dues are not used.

### 3.6 Failed orders cannot partially modify data

All validations (assignment, check-in, SKU existence, stock, credit) run before
the mutation block. Only after every check passes does the service:

- deduct product stock;
- append order items;
- update `outlet.current_due`;
- insert the order.

If any `ApiError` is raised, the transaction context rolls back. The tests
explicitly verify that insufficient stock and credit-limit failures leave stock,
outlet due, order rows, and order-item rows unchanged
(`tests/integration/test_orders.py`). The concurrency test verifies that two
simultaneous orders for six units against stock of ten produce exactly one
success, final stock of four, and one due increase
(`tests/integration/test_concurrency.py`).

### 3.7 Automated tests

Command:

```text
uv run pytest -v
```

Observed result:

```text
36 passed, 1 warning
```

Coverage:

- Haversine math: zero distance, one degree of latitude, Delhi–Mumbai,
  symmetry.
- Geofence accept/reject and the inclusive 500 m boundary.
- Beat-plan sorting, deterministic no-origin ordering, `visited_today`,
  missing rep, no-beat payload, partial coordinates, required date, weekday
  selection.
- Check-in success, within-radius success, `> 500 m` rejection, unassigned rep,
  missing rep/outlet, invalid coordinates.
- Order success with stock decrease and due increase, duplicate-SKU
  consolidation, exact-credit-limit acceptance.
- Insufficient stock and credit-limit rejection with no partial changes.
- Missing same-day check-in and previous-day check-in rejection.
- Unknown SKU, missing rep/outlet, unassigned rep, invalid payload.
- Concurrent oversell protection.
- Seed idempotency and health endpoint.

The single warning is Starlette's upstream deprecation notice about `httpx` in
`TestClient`; it does not affect the application.

### 3.8 Secrets

- `git ls-files` contains `.env.example` but no `.env`, key file, credential
  file, or secret file.
- `git log --all -- .env` returns no commits.
- `.gitignore` ignores `.env` and `.env.*`, while re-including
  `.env.example`.
- `.env.example` contains only placeholders such as
  `replace-with-a-strong-password`.
- `docker-compose.yml` reads `POSTGRES_PASSWORD` from the environment; it does
  not embed a password.
- A scan of tracked source/configuration files found no API keys or hard-coded
  credentials.

### 3.9 README against the actual project

The README was reviewed against the repository. Its commands, paths, table
names, environment variables, endpoint URLs, status codes, and sample responses
match the implementation. The audit added:

- an explicit **Dependencies and justifications** section required by the PDF;
- a **Step-by-step implementation approach** section;
- the exact-boundary test coverage note and updated test count.

The README already documented setup, migrations, seed data, Swagger, sample
cURL requests, transaction/locking design, N+1 avoidance, assumptions, and
limitations.

### 3.10 Git history and push state

The audited history is incremental and preserves the original initial commit:

```text
45e00f0 Initial commit
f0748af chore: bootstrap Python project, configuration and PostgreSQL setup
359a6e2 feat: add eight RTM domain models and initial Alembic migration
35cc0e0 feat: add Pydantic schemas and repository data-access layer
7676d68 feat: implement daily beat planning with Haversine distance sorting
0f7df69 feat: implement geofence validation and store check-in
446b1bc feat: implement atomic secondary order processing with row locks
a66d669 feat: expose versioned API, Swagger docs and health endpoint
614a674 feat: add idempotent one-command FMCG seed script
ca21c51 test: add Haversine unit tests and PostgreSQL integration suite
7fae51d docs: document setup, architecture, API usage and design decisions
```

Before the audit, `HEAD`, local `main`, and `origin/main` all pointed to
`7fae51d`. The audit fixes were committed after this baseline and pushed to the
existing `main` branch. The final `HEAD` is the pushed `main` tip; verify with:

```powershell
git status -sb
git log --oneline -3
git ls-remote origin refs/heads/main
```

---

## 4. Genuine gaps found and disposition

| Gap | Severity | Disposition |
|---|---|---|
| README did not explicitly list dependencies with justifications, which the PDF requires | Documentation gap | Fixed: added **Dependencies and justifications** |
| README lacked a concise step-by-step implementation narrative | Documentation gap | Fixed: added **Step-by-step implementation approach** |
| Test suite did not assert the exact inclusive 500 m boundary, although the code was correct | Test-coverage gap | Fixed: added exact-`500.0 m` acceptance and `500.01 m` rejection tests |
| Docker Compose runtime could not be executed because `docker` is not installed | Environment limitation, not a code defect | Compose YAML parsed successfully; startup remains unverified here |
| No authentication/RBAC, no `parse-note` bonus endpoint, rejected orders not persisted, one beat per rep per weekday | Documented design decisions / out-of-scope or optional items | No change; documented in README |

**No functional defects were found** in the models, migration, routes, services,
Haversine calculation, geofence threshold, transaction, row locking, rollback
behaviour, seed script, or endpoint contracts.

---

## 5. Commands run and observed results

```text
uv run pytest -v
  → 36 passed, 1 warning (≈1.4–1.5 s on the audit runs)

uvx ruff check .
  → All checks passed!

uvx ruff format --check .
  → 62 files already formatted

uv run alembic check
  → No new upgrade operations detected. (exit code 0)

uv run python seed.py
  → distributors: 1, sales_reps: 2, beats: 2, outlets: 5, products: 5,
    visits: 0 (exit code 0)

uv run uvicorn app.main:app --port 8124
  → GET /health        200 {"status":"ok","database":"ok","version":"1.0.0"}
  → GET /docs          200
  → GET /openapi.json  200
  → GET /api/v1/reps/rep_1/beat-plan?date=2026-12-14&lat=28.7980&lng=76.1325
       200, outlets sorted 62.81 m → 688.88 m → 955.81 m

docker --version
  → not recognized (Docker is not installed)

PyYAML parse of docker-compose.yml
  → services=['db'], volumes=['fmcg_pgdata'], image=postgres:16-alpine,
    healthcheck present

git ls-files | secret scan
  → no .env, key, or credential files tracked

git log --all -- .env
  → no commits

git ls-remote origin refs/heads/main
  → matches the pushed local main tip after the audit commits
```

---

## 6. Exact remaining actions

**Required for the assignment:** none.

**Optional, depending on the reviewer's environment:**

1. On a machine with Docker installed, run:
   ```powershell
   docker compose up -d --wait db
   docker compose ps
   ```
   This is the only verification that could not be performed here.
2. If the PostgreSQL volume existed before `docker/init-test-db.sql` was added,
   create the test database once:
   ```powershell
   docker compose exec db createdb -U fmcg_user fmcg_rtm_test
   ```
3. The optional LLM `parse-note` endpoint is intentionally not implemented and
   is explicitly documented as omitted.

---

## 7. Final conclusion

The implementation satisfies the assignment's functional and structural
requirements. The Haversine implementation and the `> 500 m` rejection rule are
correct. Orders are validated before mutation and committed atomically inside a
single PostgreSQL transaction with deterministic row locks. Automated tests
exercise the required success and failure paths, including rollback and
concurrency. No real secrets are committed, and the change history is
incremental and pushed to the existing `main` branch.

The only unverified item is Docker Compose **runtime** startup, due to the
absence of Docker on the audit machine; its YAML has been parsed and validated.
