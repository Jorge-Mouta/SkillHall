# Schema Compatibility & Data Stewardship Rules

## Breaking Changes (`BLOCKER-SCHEMA`)
- Removing or renaming an existing property without an overlapping deprecation window.
- Changing a property's primitive type (e.g., `integer` -> `string`, `number` -> `boolean`).
- Adding a new `required` property without a producer-side default or schema major-version bump.
- Changing physical units, currency scale, or timezone semantics in place (`UNIT-DRIFT`).

## PII Governance (`BLOCKER-PII`)
- Fields matching `email`, `phone`, `ssn`, `tax_id`, `passport`, `ip_address`, `date_of_birth`, or `full_name` must declare explicit `x-pii` or `classification` metadata.
