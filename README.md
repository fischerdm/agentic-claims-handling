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
| `scripts/walkthrough.py` | – | Calls the API: reports a claim and uploads its documents |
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

## Agent: completeness check

`src/claims_agent/` is an AI agent built with [deepagents](https://docs.langchain.com/oss/python/deepagents/overview) on Claude. It checks claims for missing documents and drafts an email to the policyholder for each incomplete one. It only drafts; it never sends anything and never changes a claim.

With the server running and `ANTHROPIC_API_KEY` set:

```bash
uv run python -m claims_agent 2        # check claim 2
uv run python -m claims_agent --open   # check all notified and in_review claims
```

Drafts land in `outbox/<claim_number>.md`.

- The agent uses the HTTP API as `agent:claims-bot`, so business rules and the audit log apply to it.
- The workflow, email template and document descriptions are in [skills/completeness-check/SKILL.md](src/claims_agent/skills/completeness-check/SKILL.md).
- The agent's own filesystem (`ls`, `read_file`, `write_file`, ...) is separate from claim documents. It can write only to `/drafts/` (mapped to `outbox/`); every other write is blocked in code. See [agent.py](src/claims_agent/agent.py).

## Endpoints

- `POST /claims`: report a new loss (FNOL)
- `GET /claims?status=in_review`: list claims, optionally filtered
- `GET /claims/{id}`: one claim with documents, audit log and missing documents
- `POST /claims/{id}/documents`: upload a document
- `POST /claims/{id}/status`: change status (rules enforced)

## Walkthrough: report a claim and upload its documents

This walkthrough starts from a freshly seeded database (`uv run python scripts/seed.py`), which already contains claims 1–3. Each step is done in http://127.0.0.1:8000/docs: expand the endpoint, click **Try it out**, fill in the fields and click **Execute**. Leave **x-actor** empty; it then defaults to `customer`. Timestamps in the responses will differ.

### 1. Report a claim: `POST /claims`

Request body:

```json
{
  "policy_number": "P-1001",
  "claim_type": "water_damage",
  "loss_date": "2026-11-25",
  "description": "Washing machine leaked, bathroom floor wet"
}
```

Response: **201 Created**

```json
{
  "id": 4,
  "claim_number": "CL-2026-00004",
  "claim_type": "water_damage",
  "status": "notified",
  "loss_date": "2026-11-25",
  "notified_at": "2026-11-29T10:05:23.943386",
  "description": "Washing machine leaked, bathroom floor wet"
}
```

- `id` is the technical ID used in URLs. `claim_number` is the human-readable reference.
- New claims always start with status `notified`.
- `loss_date` can't be in the future and has to fall within the policy's validity period. The seeded policy `P-1001` is valid from 2026-01-01 to 2026-12-31, so pick a date in that range (and not after today). `P-1003` is expired, so you can use it to see a **409** error.

### 2. Retrieve the claim: `GET /claims/{claim_id}`

Set `claim_id` to `4`.

Response: **200 OK**

```json
{
  "id": 4,
  "claim_number": "CL-2026-00004",
  "claim_type": "water_damage",
  "status": "notified",
  "loss_date": "2026-11-25",
  "notified_at": "2026-11-29T10:05:23.943386",
  "description": "Washing machine leaked, bathroom floor wet",
  "policy_number": "P-1001",
  "holder_name": "Maria Keller",
  "documents": [],
  "events": [
    {
      "timestamp": "2026-11-29T10:05:23.945137",
      "actor": "customer",
      "action": "fnol_reported",
      "details": "water_damage on 2026-11-25"
    }
  ],
  "missing_documents": ["photo", "repair_estimate"]
}
```

Besides the claim itself, the response has three lists:

- `documents`: the uploaded documents, none yet.
- `events`: the audit log of everything that happened to the claim, and by whom.
- `missing_documents`: the documents a water damage claim requires that haven't been uploaded yet.

### 3. Add a document: `POST /claims/{claim_id}/documents`

Set `claim_id` to `4`, choose `doc_type` `repair_estimate`, and pick any file for `file`. The service doesn't check the file's content or type.

Response: **201 Created**

```json
{
  "id": 4,
  "doc_type": "repair_estimate",
  "filename": "estimate.txt",
  "uploaded_at": "2026-11-29T10:05:23.986886"
}
```

The `id` here is the **document's** ID. It's `4` because the seed data already contains three documents, and has nothing to do with the claim ID.

The file is saved as `storage/CL-2026-00004/<random_id>_estimate.txt`, and the claim's folder is created with this first upload. See [docs/architecture.md](docs/architecture.md) for the storage layout.

Repeat with `doc_type` `photo` and another file. `GET /claims/4` then shows both files under `documents`, two `document_added` entries under `events`, and `missing_documents: []`.

### The same steps from the terminal

With the server running, you can do the same steps with curl or Python instead of the `/docs` page.

**curl** (from a second terminal; this assumes a freshly seeded database, so that the new claim gets ID 4):

```bash
# 1. Report a claim
curl -X POST http://127.0.0.1:8000/claims \
  -H "Content-Type: application/json" \
  -d '{"policy_number": "P-1001", "claim_type": "water_damage",
       "loss_date": "2026-11-25",
       "description": "Washing machine leaked, bathroom floor wet"}'

# 2. Retrieve the claim
curl http://127.0.0.1:8000/claims/4

# 3. Add documents (any files work)
echo "Repair estimate: bathroom floor EUR 1,200." > estimate.txt
echo "fake image" > bathroom.jpg
curl -F doc_type=repair_estimate -F file=@estimate.txt http://127.0.0.1:8000/claims/4/documents
curl -F doc_type=photo -F file=@bathroom.jpg http://127.0.0.1:8000/claims/4/documents
```

- `-H "Content-Type: application/json"` tells the API that the body is JSON.
- `-F` sends a form upload, which is what the documents endpoint expects.
- To set the actor, add `-H "X-Actor: customer:maria"`.
- To pretty-print a response, append `| python -m json.tool`.

**Python:** [scripts/walkthrough.py](scripts/walkthrough.py) does all three steps with `httpx`:

```bash
uv run python scripts/walkthrough.py
```

```
1. Reported CL-2026-00004 (id 4), status notified
2. Missing documents: ['photo', 'repair_estimate']
3. Uploaded repair_estimate: estimate.txt (document id 4)
3. Uploaded photo: bathroom.jpg (document id 5)
   Missing documents now: []
   Events: ['fnol_reported', 'document_added', 'document_added']
```

The script reads the claim ID from the response, so it works even when the database isn't freshly seeded. Each run reports a new claim.
