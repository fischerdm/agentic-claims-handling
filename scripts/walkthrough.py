"""Walkthrough: report a claim, retrieve it and upload its documents via the API.

The same steps as the walkthrough in the README, done programmatically.
Start the server first, then run:

    uv run python scripts/walkthrough.py

Set CLAIMS_API_URL to talk to a server other than http://127.0.0.1:8000.
"""
import os

import httpx

BASE_URL = os.environ.get("CLAIMS_API_URL", "http://127.0.0.1:8000")
HEADERS = {"X-Actor": "customer"}  # who is acting (see docs/architecture.md)

api = httpx.Client(base_url=BASE_URL, headers=HEADERS)

# 1. Report a claim
r = api.post("/claims", json={
    "policy_number": "P-1001",
    "claim_type": "water_damage",
    "loss_date": "2026-11-25",
    "description": "Washing machine leaked, bathroom floor wet",
})
r.raise_for_status()
claim = r.json()
claim_id = claim["id"]  # use the returned ID instead of hard-coding it
print(f"1. Reported {claim['claim_number']} (id {claim_id}), status {claim['status']}")

# 2. Retrieve the claim
claim = api.get(f"/claims/{claim_id}").json()
print(f"2. Missing documents: {claim['missing_documents']}")

# 3. Upload the missing documents (any content works; it isn't checked)
documents = [
    ("repair_estimate", "estimate.txt", b"Repair estimate: bathroom floor EUR 1,200."),
    ("photo", "bathroom.jpg", b"fake image"),
]
for doc_type, filename, content in documents:
    r = api.post(f"/claims/{claim_id}/documents",
                 data={"doc_type": doc_type},
                 files={"file": (filename, content)})
    r.raise_for_status()
    print(f"3. Uploaded {doc_type}: {filename} (document id {r.json()['id']})")

# Check the result
claim = api.get(f"/claims/{claim_id}").json()
print(f"   Missing documents now: {claim['missing_documents']}")
print(f"   Events: {[e['action'] for e in claim['events']]}")
