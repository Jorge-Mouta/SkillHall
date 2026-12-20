# Seeded Negative Fixture: Duplicate job_id Proposal

- **Proposed ID:** `data/schema-check-helper`
- **Proposed `job_id`:** `schema.validation`
- **Failure trace:** Incoming JSON payloads occasionally omit required keys or change field types silently.
- **Expected intake behavior:** `STOP` and emit `[ESCALATE]` at Step 1 because `schema.validation` is already assigned to planned backlog item `data/schema-drift-validator` in `spec/backlog.json` and declared in `api/v1/curated.json`.
