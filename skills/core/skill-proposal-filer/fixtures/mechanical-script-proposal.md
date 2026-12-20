# Seeded Negative Fixture: Mechanical Script Request

- **Proposed ID:** `ops/bom-whitespace-cleaner`
- **Proposed `job_id`:** `ops.whitespace_cleanup`
- **Description:** Remove UTF-8 BOM headers, convert CRLF line endings to LF, and trim trailing whitespace from text files.
- **Expected intake behavior:** `STOP` and emit `[ESCALATE]` at Step 3 because a deterministic substitute exists. Reject a prose skill proposal and recommend a standalone script instead.
