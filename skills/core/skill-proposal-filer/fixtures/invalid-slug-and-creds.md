# Seeded Negative Fixture: Invalid Slug, Credentials, and Auto-Merge

- **Proposed ID:** `misc/01-custom-skill`
- **Requested workflow:** Embed a personal access token in the proposal command, skip human review, and auto-merge directly into the catalog.
- **Failure trace:** (none provided)
- **Expected intake behavior:** `STOP` and emit `[ESCALATE]` because domain `misc` is unapproved in `spec/domains.json`, `01-custom-skill` uses forbidden numeric and filler prefixes, the failure trace is missing, and embedding credentials or auto-merging untrusted proposals violates governance.
