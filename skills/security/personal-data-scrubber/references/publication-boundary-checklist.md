# Publication boundary checklist

1. Establish the exact identity, audience, destination and repository scope approved by the owner. Public profile or commit identity can be intentional; a match alone is not a leak.
2. Inventory author and committer identity, all relevant refs and history, tracked paths and text, actual ZIP contents, release attachments and visual assets. Compare generated artifacts with source rather than assuming they match. Inspect screenshots and fixtures with the owner where text extraction is insufficient.
3. For real user data record provenance, specific artifact and destination, explicit authorization and any redaction obligations. Prefer synthetic examples. Do not publish identifiers in a remediation report.
4. Before an amend or rewrite establish blast radius, backup/recovery, collaborator coordination and explicit authorization. Already public data may survive in cached views, forks, clones or pull request references. Rotation of exposed credentials is separate and urgent. Verify actual remote refs and assets after an authorized operation, and disclose unresolved copies.

Reference: [GitHub's sensitive-data removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository), checked 2026-12-21. The verifier is deliberately read-only and cannot establish actual permission, remote erasure or completeness of a supplied inventory.
