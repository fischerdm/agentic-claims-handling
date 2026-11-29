"""Reset the database and fill it with fake test data.

Note: claims and documents are created THROUGH ClaimService, not by writing
rows directly - so the business rules and the audit log apply here too.

Run with:  uv run python scripts/seed.py
"""
import shutil
from datetime import date, timedelta

from claims.database import Base, SessionLocal, engine
from claims.models import ClaimStatus, ClaimType, DocumentType, Policy
from claims.services import BusinessRuleViolation, ClaimService
from claims.storage import LocalStorage

# Start from scratch
Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)  # creates the tables from the ORM classes
shutil.rmtree("storage", ignore_errors=True)

session = SessionLocal()
service = ClaimService(session, LocalStorage())
today = date.today()

session.add_all([
    Policy(policy_number="P-1001", holder_name="Maria Keller",
           valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31), deductible=500),
    Policy(policy_number="P-1002", holder_name="Jonas Weber",
           valid_from=date(2026, 3, 1), valid_to=date(2027, 2, 28), deductible=300),
    Policy(policy_number="P-1003", holder_name="Lea Fischer",  # expired
           valid_from=date(2025, 1, 1), valid_to=date(2025, 12, 31), deductible=250),
])
session.commit()

# Claim 1: motor theft, complete documents
c1 = service.report_fnol("P-1001", ClaimType.MOTOR_THEFT, today - timedelta(days=10),
                         "Car stolen from parking garage overnight", actor="customer")
service.add_document(c1.id, DocumentType.POLICE_REPORT, "police_report.txt",
                     b"Police report no. 2026-4471: theft of VW Golf, plate M-AB 123.",
                     actor="customer")
service.add_document(c1.id, DocumentType.KEY_CONFIRMATION, "car_keys.txt",
                     b"Both car keys (2 of 2) handed over to the insurer.", actor="customer")

# Claim 2: water damage, photo missing
c2 = service.report_fnol("P-1002", ClaimType.WATER_DAMAGE, today - timedelta(days=4),
                         "Burst pipe in kitchen, floor damaged", actor="customer")
service.add_document(c2.id, DocumentType.REPAIR_ESTIMATE, "estimate.txt",
                     b"Repair estimate: floor replacement EUR 3,850.", actor="customer")

# Claim 3: motor theft, no documents yet
service.report_fnol("P-1002", ClaimType.MOTOR_THEFT, today - timedelta(days=1),
                    "Motorbike stolen in front of the house", actor="customer")

# Demonstrate business rules
service.change_status(c1.id, ClaimStatus.IN_REVIEW, actor="handler:anna")
service.change_status(c2.id, ClaimStatus.IN_REVIEW, actor="handler:anna")

for label, action in [
    ("FNOL on expired policy", lambda: service.report_fnol(
        "P-1003", ClaimType.WATER_DAMAGE, today - timedelta(days=2), None, actor="customer")),
    ("Approve claim with missing photo", lambda: service.change_status(
        c2.id, ClaimStatus.APPROVED, actor="handler:anna")),
    ("Jump from in_review back to notified", lambda: service.change_status(
        c1.id, ClaimStatus.NOTIFIED, actor="handler:anna")),
]:
    try:
        action()
        print(f"UNEXPECTED: '{label}' was allowed")
    except BusinessRuleViolation as e:
        session.rollback()
        print(f"Blocked as expected - {label}: {e}")

print()
for claim in service.list_claims():
    missing = [str(m) for m in service.missing_documents(claim.id)]
    print(f"{claim.claim_number}  {claim.claim_type:<13} {claim.status:<10} "
          f"missing: {missing or 'nothing'}")

session.close()
