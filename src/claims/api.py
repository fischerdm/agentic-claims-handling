"""API LAYER (FastAPI).

Endpoints are thin: translate HTTP <-> Python, call the service, done.
Run with:  uv run uvicorn claims.api:app --reload   then open http://127.0.0.1:8000/docs
"""
from datetime import date, datetime

from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from claims.database import SessionLocal
from claims.models import ClaimStatus, ClaimType, DocumentType
from claims.services import BusinessRuleViolation, ClaimService, NotFound
from claims.storage import LocalStorage

app = FastAPI(title="Claims Simulation")


# --- Dependency: one database session per request --------------------------

def get_service():
    session = SessionLocal()
    try:
        yield ClaimService(session, LocalStorage())
    finally:
        session.close()


# --- Map business errors to HTTP status codes -------------------------------

@app.exception_handler(NotFound)
def not_found(request: Request, exc: NotFound):
    return JSONResponse(status_code=404, content={"error": str(exc)})


@app.exception_handler(BusinessRuleViolation)
def rule_violation(request: Request, exc: BusinessRuleViolation):
    return JSONResponse(status_code=409, content={"error": str(exc)})


# --- Schemas: the shape of data going in and out ---------------------------
# (Pydantic models - separate from ORM models on purpose: the API decides
#  what the outside world sees, e.g. "version" is not exposed.)

class FnolIn(BaseModel):
    policy_number: str
    claim_type: ClaimType
    loss_date: date
    description: str | None = None


class StatusChangeIn(BaseModel):
    new_status: ClaimStatus
    reason: str | None = None


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # allow building from ORM objects
    id: int
    claim_number: str
    claim_type: ClaimType
    status: ClaimStatus
    loss_date: date
    notified_at: datetime
    description: str | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    doc_type: DocumentType
    filename: str
    uploaded_at: datetime


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    timestamp: datetime
    actor: str
    action: str
    details: str | None


class ClaimDetailOut(ClaimOut):
    policy_number: str
    holder_name: str
    documents: list[DocumentOut]
    events: list[EventOut]
    missing_documents: list[DocumentType]


# --- Endpoints -------------------------------------------------------------
# The X-Actor header says who is calling (no real login in the simulation).

@app.post("/claims", response_model=ClaimOut, status_code=201)
def report_fnol(body: FnolIn, x_actor: str = Header("customer"),
                service: ClaimService = Depends(get_service)):
    return service.report_fnol(body.policy_number, body.claim_type, body.loss_date,
                               body.description, actor=x_actor)


@app.get("/claims", response_model=list[ClaimOut])
def list_claims(status: ClaimStatus | None = None,
                service: ClaimService = Depends(get_service)):
    return service.list_claims(status)


@app.get("/claims/{claim_id}", response_model=ClaimDetailOut)
def get_claim(claim_id: int, service: ClaimService = Depends(get_service)):
    claim = service.get_claim(claim_id)
    return {
        **ClaimOut.model_validate(claim).model_dump(),
        "policy_number": claim.policy.policy_number,
        "holder_name": claim.policy.holder_name,
        "documents": claim.documents,
        "events": claim.events,
        "missing_documents": service.missing_documents(claim_id),
    }


@app.post("/claims/{claim_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(claim_id: int, doc_type: DocumentType = Form(...),
                          file: UploadFile = File(...), x_actor: str = Header("customer"),
                          service: ClaimService = Depends(get_service)):
    content = await file.read()
    return service.add_document(claim_id, doc_type, file.filename or "upload", content,
                                actor=x_actor)


@app.post("/claims/{claim_id}/status", response_model=ClaimOut)
def change_status(claim_id: int, body: StatusChangeIn, x_actor: str = Header("handler"),
                  service: ClaimService = Depends(get_service)):
    return service.change_status(claim_id, body.new_status, actor=x_actor, reason=body.reason)
