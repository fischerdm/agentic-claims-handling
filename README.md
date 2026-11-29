# Claims Simulation (minimal)

```
   UI / Agent / other systems
              │  HTTP requests  (GET /claims/17, POST /claims/17/documents)
   ┌──────────▼───────────────────┐
   │  API Layer  ← FastAPI        │   receives requests, checks input,
   │                              │   calls the right service, returns JSON
   ├──────────────────────────────┤
   │  Business Logic  ← plain Python classes (ClaimService, …)
   ├──────────────────────────────┤
   │  Data Access  ← SQLAlchemy (ORM)
   └──────────────────────────────┘
```

| File | Layer | What's in it |
|---|---|---|
| `src/claims/api.py` | API | FastAPI endpoints + request/response schemas |
| `src/claims/services.py` | Business logic | `ClaimService`, status transitions, required documents |
| `src/claims/models.py` | Data access | SQLAlchemy ORM models + Enums |
| `src/claims/database.py` | Data access | Connection to SQLite (`claims.db`) |
| `src/claims/storage.py` | Storage | Document files in the `storage/` folder |
| `scripts/seed.py` | – | Resets the database and creates fake claims |
| `tests/` | – | Tests (pytest) |

For how data moves through the layers (DTOs, entities) and the design decisions behind it, see [docs/architecture.md](docs/architecture.md).

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Run

Run from the project root (`claims.db` and `storage/` are created there):

```bash
uv run python scripts/seed.py
uv run uvicorn claims.api:app --reload
```

Then open http://127.0.0.1:8000/docs to try the endpoints in the browser.

## Endpoints

- `POST /claims`: report a new loss (FNOL)
- `GET /claims?status=in_review`: list claims, optionally filtered
- `GET /claims/{id}`: one claim with documents, audit log and missing documents
- `POST /claims/{id}/documents`: upload a document
- `POST /claims/{id}/status`: change status (rules enforced)
