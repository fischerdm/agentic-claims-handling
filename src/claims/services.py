"""BUSINESS LOGIC LAYER.

All rules live here. The API, a seed script, and later the AI agent all go
through ClaimService - so the rules apply no matter who is asking.
"""
import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from claims.models import Claim, ClaimEvent, ClaimStatus, ClaimType, Document, DocumentType, Policy
from claims.storage import LocalStorage


# --- Rules as data ---------------------------------------------------------

# Which status may follow which.
ALLOWED_TRANSITIONS: dict[ClaimStatus, set[ClaimStatus]] = {
    ClaimStatus.NOTIFIED: {ClaimStatus.IN_REVIEW, ClaimStatus.REJECTED},
    ClaimStatus.IN_REVIEW: {ClaimStatus.APPROVED, ClaimStatus.REJECTED},
    ClaimStatus.APPROVED: {ClaimStatus.CLOSED},
    ClaimStatus.REJECTED: {ClaimStatus.CLOSED},
    ClaimStatus.CLOSED: set(),
}

# Which documents a claim of each type needs.
REQUIRED_DOCUMENTS: dict[ClaimType, set[DocumentType]] = {
    ClaimType.MOTOR_THEFT: {DocumentType.POLICE_REPORT, DocumentType.KEY_CONFIRMATION},
    ClaimType.WATER_DAMAGE: {DocumentType.REPAIR_ESTIMATE, DocumentType.PHOTO},
}


# --- Errors ----------------------------------------------------------------

class NotFound(Exception):
    pass


class BusinessRuleViolation(Exception):
    pass


# --- Service ---------------------------------------------------------------

class ClaimService:
    def __init__(self, session: Session, storage: LocalStorage):
        self.session = session
        self.storage = storage

    # -- reading --

    def get_claim(self, claim_id: int) -> Claim:
        claim = self.session.get(Claim, claim_id)
        if claim is None:
            raise NotFound(f"Claim {claim_id} not found")
        return claim

    def list_claims(self, status: ClaimStatus | None = None) -> list[Claim]:
        query = select(Claim).order_by(Claim.id)
        if status is not None:
            query = query.where(Claim.status == status)
        return list(self.session.scalars(query))

    def missing_documents(self, claim_id: int) -> list[DocumentType]:
        claim = self.get_claim(claim_id)
        required = REQUIRED_DOCUMENTS[claim.claim_type]
        received = {doc.doc_type for doc in claim.documents}
        return sorted(required - received)

    # -- writing --

    def report_fnol(
        self,
        policy_number: str,
        claim_type: ClaimType,
        loss_date: date,
        description: str | None,
        actor: str,
    ) -> Claim:
        policy = self.session.scalar(select(Policy).where(Policy.policy_number == policy_number))
        if policy is None:
            raise NotFound(f"Policy {policy_number} not found")
        if loss_date > date.today():
            raise BusinessRuleViolation("Loss date cannot be in the future")
        if not (policy.valid_from <= loss_date <= policy.valid_to):
            raise BusinessRuleViolation(
                f"Policy {policy_number} was not valid on {loss_date} "
                f"(valid {policy.valid_from} to {policy.valid_to})"
            )

        count = self.session.scalar(select(func.count(Claim.id))) or 0
        claim = Claim(
            claim_number=f"CL-{date.today().year}-{count + 1:05d}",
            policy=policy,
            claim_type=claim_type,
            loss_date=loss_date,
            description=description,
        )
        self.session.add(claim)
        self._log(claim, actor, "fnol_reported", f"{claim_type} on {loss_date}")
        self.session.commit()
        return claim

    def add_document(
        self, claim_id: int, doc_type: DocumentType, filename: str, content: bytes, actor: str
    ) -> Document:
        claim = self.get_claim(claim_id)
        if claim.status == ClaimStatus.CLOSED:
            raise BusinessRuleViolation("Cannot add documents to a closed claim")

        key = f"{claim.claim_number}/{uuid.uuid4().hex[:8]}_{filename}"
        self.storage.save(key, content)  # 1. file goes to storage

        doc = Document(claim=claim, doc_type=doc_type, filename=filename, storage_key=key)
        self.session.add(doc)            # 2. metadata goes to the database
        self._log(claim, actor, "document_added", f"{doc_type}: {filename}")
        self.session.commit()
        return doc

    def change_status(
        self, claim_id: int, new_status: ClaimStatus, actor: str, reason: str | None = None
    ) -> Claim:
        claim = self.get_claim(claim_id)
        old_status = claim.status

        if new_status not in ALLOWED_TRANSITIONS[old_status]:
            raise BusinessRuleViolation(f"Cannot change status from {old_status} to {new_status}")
        if new_status == ClaimStatus.APPROVED:
            missing = self.missing_documents(claim_id)
            if missing:
                raise BusinessRuleViolation(
                    f"Cannot approve: missing documents {[str(m) for m in missing]}"
                )
        if new_status == ClaimStatus.REJECTED and not reason:
            raise BusinessRuleViolation("A rejection needs a reason")

        claim.status = new_status
        details = f"{old_status} -> {new_status}" + (f" ({reason})" if reason else "")
        self._log(claim, actor, "status_changed", details)
        self.session.commit()
        return claim

    # -- helpers --

    def _log(self, claim: Claim, actor: str, action: str, details: str | None = None) -> None:
        self.session.add(ClaimEvent(claim=claim, actor=actor, action=action, details=details))
