"""DATA ACCESS LAYER: the ORM models.

Each class = one table, each attribute = one column.
No business rules here - only what the data looks like.
"""
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from claims.database import Base


# --- Enums: fixed sets of allowed values -----------------------------------

class ClaimStatus(StrEnum):
    NOTIFIED = "notified"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    CLOSED = "closed"


class ClaimType(StrEnum):
    MOTOR_THEFT = "motor_theft"
    WATER_DAMAGE = "water_damage"


class DocumentType(StrEnum):
    POLICE_REPORT = "police_report"
    KEY_CONFIRMATION = "key_confirmation"
    REPAIR_ESTIMATE = "repair_estimate"
    PHOTO = "photo"
    INVOICE = "invoice"


# --- Tables ----------------------------------------------------------------

class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    policy_number: Mapped[str] = mapped_column(unique=True, index=True)
    holder_name: Mapped[str]
    valid_from: Mapped[date]
    valid_to: Mapped[date]
    deductible: Mapped[float]  # simplification; real systems use Decimal for money

    claims: Mapped[list["Claim"]] = relationship(back_populates="policy")


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_number: Mapped[str] = mapped_column(unique=True, index=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id"))
    claim_type: Mapped[ClaimType]
    loss_date: Mapped[date]
    notified_at: Mapped[datetime] = mapped_column(default=datetime.now)
    description: Mapped[str | None]
    status: Mapped[ClaimStatus] = mapped_column(default=ClaimStatus.NOTIFIED)

    # Optimistic locking: SQLAlchemy increases this on every save and refuses
    # to save if someone else changed the row in the meantime.
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}

    policy: Mapped[Policy] = relationship(back_populates="claims")
    documents: Mapped[list["Document"]] = relationship(back_populates="claim")
    events: Mapped[list["ClaimEvent"]] = relationship(
        back_populates="claim", order_by="ClaimEvent.timestamp"
    )


class Document(Base):
    """Metadata only - the file itself lives in storage (see storage.py)."""
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"))
    doc_type: Mapped[DocumentType]
    filename: Mapped[str]
    storage_key: Mapped[str]  # the "pointer" to the file in storage
    uploaded_at: Mapped[datetime] = mapped_column(default=datetime.now)

    claim: Mapped[Claim] = relationship(back_populates="documents")


class ClaimEvent(Base):
    """Append-only audit log: who did what, when."""
    __tablename__ = "claim_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"))
    timestamp: Mapped[datetime] = mapped_column(default=datetime.now)
    actor: Mapped[str]       # e.g. "customer", "handler:anna", "agent"
    action: Mapped[str]      # e.g. "fnol_reported", "status_changed"
    details: Mapped[str | None]

    claim: Mapped[Claim] = relationship(back_populates="events")
