---
name: personal-data-scrubber
description: "Audit and remediate public-release boundaries for personal identifiers in repository history, tracked files, build archives, screenshots, fixtures and debug output. Use before a public push, release, store submission or sharing of artifacts, or when evaluating already published personal data. Do not use for runtime PII auditing, credential scanning alone, legal compliance decisions, or unauthorized history rewrites."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "privacy,publication,personal-data,git-history,release-assets"
  status: "VERIFIED"
---

# Personal data scrubber

Layer 1 contract and deterministic fixture verification. Empirical Gate 7 is separate.

## Inputs and capability contract

- Intended public identities, repository/ref scope, tracked file and archive inventories, screenshots/fixtures, intended audience, and artifact-specific consent evidence where applicable.
- `list_workspace`: inventory publication boundaries; `read_target`: inspect sanitized history and artifacts; `search_corpus`: locate identifiers and source propagation; `run_verifier`: key evidence checks; `propose_diff`: plan minimal remediation; `verify_state`: verify local and authorized public state; `emit_report`: redact findings and unresolved exposure.

## Procedure

1. Read `references/publication-boundary-checklist.md`. Confirm authorized public identity and audience. Inventory author and committer fields for all in-scope commits/refs, tracked and historically exposed files, tags/releases, actual post-build archives, screenshots, fixtures, and debug exports. Do not expose matched personal values in reports or tool output.
2. Inspect content for personal names/emails/handles, absolute home/user paths, machine-specific identifiers and consent-dependent real user data. Separate identifiers from generic token-like words. Delegate credential exposure to the existing secret-scanning workflow and rotate affected credentials through the owner. Use synthetic fixtures when consent is absent.
3. Review publication evidence with `scripts/audit_publication_privacy.py --input <path> --format json`: JSON `approved_identities` (exact strings authorized for public commits); `commits` records with `author`, `committer`; `files` and `assets` records with `path`, `text` (null if not inspected); `user_data` records with `artifact`, `destination`, `real_user_data` boolean and `consent` (null or object with `artifact`, `destination`, `record`). Supply sanitized inventories and bounded text inputs. The checker emits record indexes and finding classes only; it cannot establish complete history, visual privacy, or genuine consent.
4. Plan minimal remediation: neutralize unwanted identity for future commits only with authorization; substitute relative paths or synthetic data; rebuild and re-scan actual artifacts. For an unpublished affected commit, consider an explicitly authorized amend. For already-published history, assess impact and alternatives, preserve a recovery plan, inventory all affected refs/releases/forks and obtain explicit authorization before any history rewrite, ref deletion or force push. Do not claim complete erasure from a hosted repository or external copies.
5. Verify the resulting local artifacts and authorized remote release/ref/commit views. Report accessible, unreachable and unverifiable surfaces distinctly. Re-check consent for the exact artifact and destination before publication. Stop if requirements are missing or unresolved.

## STOP / escalation

- Unknown intended public identity, unauthorized personal data publication or missing destination-specific consent: `[ESCALATE]`; keep affected content private or synthetic.
- Disclosed credentials require owner-led rotation and containment; never display the secret.
- History rewriting, deletion, force push or release replacement requires separate explicit authorization after impact and recovery review. Do not assume deleting tags removes caches or other copies.
- Unknown archive contents or remote state remain unverified; do not claim readiness based only on tracked-file scans.

## Output contract

- Scope and approved identity category (never expose personal values), inventory completeness and evidence.
- Redacted findings by record/reference ID, class, severity, exposure state, minimum remediation and authorization dependencies.
- Consent review per real-data artifact, mechanical checker result, remote verification status, unresolved risks and next step.

## Degraded-mode fallback

If access or script execution is limited, manually review only supplied sanitized evidence, label uninspected boundaries and remote state `UNVERIFIED`, and do not claim cleanup. After compaction re-anchor to the exact inventories, authorization records and verification receipts.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/privacy-cases.json`
