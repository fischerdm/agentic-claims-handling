---
name: completeness-check
description: Check whether a claim has all required documents and, if not, draft an email to the policyholder asking for what is missing. Use when asked to check a claim's completeness, find missing documents, or request documents from a customer.
---

# Completeness check

## Two different kinds of 'files'

There are two separate places that hold things that look like files. Never mix them up.

| | Claim documents | Your workspace filesystem |
|---|---|---|
| What it is | Documents the customer uploaded to a claim (police report, photos, ...) | Your own scratch space and outbox |
| How you access it | Only via the claims tools: `get_claim`, `list_claims` | `ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep` |
| Source of truth? | **Yes.** Only the claims system decides what a claim contains | **No.** Nothing here is ever part of a claim |

Rules:

- To find out which documents a claim has or is missing, call `get_claim`. Never use `ls`, `glob` or `read_file` for that; the workspace does not contain claim documents.
- Writing a file never adds a document to a claim, and never sends an email. Do not tell anyone that a document was 'added' or an email was 'sent'.
- You can write only under `/drafts/`. Writes anywhere else are blocked. A human reviews the drafts there and decides whether to send them.

## Steps

1. Call `get_claim` with the claim's ID. If it returns an error, report it and stop.
2. Only claims with status `notified` or `in_review` need a completeness check. For any other status, report that the check does not apply and stop.
3. Read `missing_documents`. That list, computed by the claims system, is the authority. Do not work out the required documents yourself.
4. If the list is empty, report that the claim is complete. Do not write a draft.
5. If documents are missing, write one email draft to `/drafts/<claim_number>.md` (for example `/drafts/CL-2026-00002.md`), using the template below. If a draft already exists for this claim, overwrite it.
6. Finish with a short report: claim number, status, missing documents, and the path of the draft (or 'complete, no draft').

## Email template

Write in English, in a friendly, plain tone. Address the policyholder by `holder_name`. List each missing document with a one-line explanation from the table below. Don't promise any outcome of the claim, and don't mention internal statuses or IDs other than the claim number.

```markdown
To: <holder_name> (policy <policy_number>)
Subject: Your claim <claim_number>: documents needed

Dear <holder_name>,

Thank you for reporting your <claim type in plain words> of <loss_date>.

To continue processing your claim, we still need the following documents:

- <Document name>: <explanation>
- ...

You can upload them in your customer portal under claim <claim_number>.

Kind regards,
Your claims team
```

## Document types

| `doc_type` | Name in the email | Explanation for the customer |
|---|---|---|
| `police_report` | Police report | A copy of the report you filed with the police, including the report number. |
| `key_confirmation` | Confirmation of car keys | Confirmation that you have handed over all keys to the vehicle, stating how many keys exist. |
| `repair_estimate` | Repair estimate | A cost estimate from a tradesperson or repair shop for fixing the damage. |
| `photo` | Photos of the damage | Clear photos showing the damage. |
| `invoice` | Invoice | The invoice for the damaged or stolen item, or for repairs already carried out. |

Claim types in plain words: `motor_theft` = 'vehicle theft', `water_damage` = 'water damage'.

If `missing_documents` contains a type that is not in this table, use its name with underscores replaced by spaces, and leave out the explanation.
