# Architecture

The backend is split into layers. Each layer works with its own kind of object, and data is converted at every boundary on the way down (request) and back up (response).

## Data flow through the layers

```
Client          JSON over HTTP
   ↓↑
API layer       Pydantic schemas (FnolIn / ClaimOut)       ← DTOs
   ↓  plain arguments (str, date, enums)
   ↑  ORM objects (Claim, Document)
Service layer   ClaimService works on ORM objects
   ↓↑
Data access     SQLAlchemy ORM models (Claim, Policy, …)   ← entities
   ↓↑
Database        rows in SQLite
```

**Down (request):** the JSON body is validated into a Pydantic schema such as `FnolIn`. The endpoint unpacks it into plain arguments for `ClaimService`, the service creates or changes ORM entities such as `Claim`, and SQLAlchemy writes them as rows.

**Up (response):** SQLAlchemy loads rows as ORM objects, the service returns them, and the endpoint's `response_model` (e.g. `ClaimOut`) converts them into the response. That schema decides which fields the client sees; for example, `version` is never exposed.

## Terms

- **DTO (Data Transfer Object):** an object whose only job is to carry data across a boundary. Here, these are the Pydantic schemas in `src/claims/api.py`. `…In` schemas validate incoming request bodies, and `…Out` schemas shape responses.
- **Entity:** an object that maps to a database table. Here, these are the SQLAlchemy models in `src/claims/models.py`.
- **Endpoint:** one operation of the API, identified by HTTP method + path (e.g. `POST /claims/{claim_id}/status`). It's implemented by a decorated function in `src/claims/api.py`.
- **Actor:** whoever performs an action: a human (customer, claims handler) or a system (e.g. the agent). Every action is recorded in the claim's event log together with its actor.

## Actors and the `X-Actor` header

The simulation has no login. Callers say who they are in the `X-Actor` HTTP header, and the service writes that value into the claim's event log. The value is free text and isn't checked; it has no effect on permissions or business rules.

**Format:** `<role>` or `<role>:<name>`

| Example | Meaning |
|---|---|
| `customer` | a customer (the default for reporting a claim and uploading documents) |
| `handler` | a claims handler (the default for status changes) |
| `handler:anna` | the claims handler Anna (used in the seed data) |
| `agent:claims-bot` | the AI agent (planned) |

The name 'actor' was chosen over 'user' because it covers both humans and systems. The `X-` prefix marks a header specific to this application; it's a long-standing convention, although RFC 6648 discourages it for new headers.

In a production system, identity would come from the standard `Authorization` header (a token), and the server would derive the actor from it instead of trusting the caller. If agent and human actions need to be analysed separately, split the actor into two fields, role and name.

## Design decisions

**The service doesn't know about HTTP.** Endpoints unpack the schemas into plain arguments, so `ClaimService` never sees a Pydantic model or a request. The API, `scripts/seed.py` and, later, the agent therefore all use the same business rules.

**The service returns ORM objects (a deliberate shortcut).** A strict layered design would have the service return its own domain objects or DTOs, so nothing above the service depends on SQLAlchemy. That's skipped for now because it would need a separate class and mapping for every concept, and the `…Out` schemas already control what leaves the API. Revisit this if the ORM or database is swapped, or if the domain logic grows apart from the database model.
