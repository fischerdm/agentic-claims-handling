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

## Design decisions

**The service doesn't know about HTTP.** Endpoints unpack the schemas into plain arguments, so `ClaimService` never sees a Pydantic model or a request. The API, `scripts/seed.py` and, later, the agent therefore all use the same business rules.

**The service returns ORM objects (a deliberate shortcut).** A strict layered design would have the service return its own domain objects or DTOs, so nothing above the service depends on SQLAlchemy. That's skipped for now because it would need a separate class and mapping for every concept, and the `…Out` schemas already control what leaves the API. Revisit this if the ORM or database is swapped, or if the domain logic grows apart from the database model.
