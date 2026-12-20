# Trust-Boundary Security Audit Taxonomy

## 1. Triage Buckets
- `CONFIRMED`: Unbroken source-to-sink path with missing control verified in repo files.
- `CONDITIONAL`: Source-to-sink path verified, but exploitability depends on an external setting (`Holds if: reverse proxy does not overwrite or strip client-supplied forwarding headers`).
- `HARDENING`: Missing defense-in-depth header or redundant check while a primary control blocks exploitation.
- `REFUTED`: False positive disproved by a specific control in code (always cite `file:line`).

## 2. Primary Vulnerability Classes
- `AUTHZ-BYPASS`: Missing ownership or role check on object-level operations (IDOR/BOLA).
- `INJECTION`: Unparameterized SQL, OS command concatenation, unsafe template evaluation, or unsafe YAML/pickle deserialization.
- `SECRET-EXPOSURE`: Live API keys, private keys, or credentials committed in source.
- `SSRF-PATH`: Attacker-controlled URL fetch or unsanitized file-path traversal (`../`).
