"""Claims tools: thin wrappers around the backend's HTTP API.

Each tool returns the API's JSON as text. HTTP errors (404, 409) are returned
as text too, so the agent can read and react to them instead of crashing.
"""
import json
import os

import httpx

BASE_URL = os.environ.get("CLAIMS_API_URL", "http://127.0.0.1:8000")
ACTOR = "agent:claims-bot"  # written into the claim's audit log (see docs/architecture.md)

_api = httpx.Client(base_url=BASE_URL, headers={"X-Actor": ACTOR}, timeout=10.0)


def _call(method: str, path: str, **kwargs) -> str:
    try:
        r = _api.request(method, path, **kwargs)
    except httpx.HTTPError as e:
        return f"ERROR: could not reach the claims API at {BASE_URL}: {e}"
    if r.is_error:
        return f"ERROR {r.status_code}: {r.text}"
    return json.dumps(r.json(), indent=2)


def list_claims(status: str | None = None) -> str:
    """List claims in the claims system, optionally filtered by status.

    Args:
        status: One of 'notified', 'in_review', 'approved', 'rejected', 'closed'.
            Leave empty to list all claims.
    """
    return _call("GET", "/claims", params={"status": status} if status else None)


def get_claim(claim_id: int) -> str:
    """Get one claim from the claims system.

    The result includes the policyholder, the uploaded documents (metadata
    only), the audit log ('events') and 'missing_documents': the required
    document types that have not been uploaded yet.

    Args:
        claim_id: The claim's technical ID (the 'id' field, not the claim number).
    """
    return _call("GET", f"/claims/{claim_id}")


CLAIMS_TOOLS = [list_claims, get_claim]
