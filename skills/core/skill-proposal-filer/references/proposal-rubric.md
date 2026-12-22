# Skill Proposal Rubric

Reference checklist for `skill-proposal-filer`. Load before validating a
proposal ID, running duplicate checks, or constructing issue filing links.

## 1. Deduplication Checklist

Inspect all three sources on disk via `read_target` and `search_corpus`:

1. `api/v1/index.json`: Compare `proposed_id`, skill name, tags, and summary
   against every active published skill.
2. `api/v1/curated.json`: Match `job_id` against `job_taxonomy` and
   `skill_jobs`. Check `allowed_overlaps` before proposing any adjacent skill.
   If a `job_id` already maps to an active skill, `STOP` unless the proposal
   justifies a non-overlapping boundary.
3. `spec/backlog.json`: Check planned items by `id`, `job_id`, and `notes`. If
   a planned backlog item already covers the gap, link to it and `STOP` rather
   than filing a duplicate proposal.

If any source cannot be inspected locally, emit `[UNVERIFIED-CATALOG-SCAN]` and
do not claim zero duplicates.

## 2. Slug Grammar and Domain Rules (`spec/domains.json`)

Every proposed canonical ID must satisfy all constraints:

- Format: `<domain>/<subject>-<role>`.
- Domain must be an approved key in `spec/domains.json` (`core`, `writing`,
  `code`, `ops`, `research`, `data`, `security`, `design`).
- Slug regex: `^[a-z][a-z0-9]*(-[a-z0-9]+){1,4}$` (2-5 lowercase words,
  starting with a letter, max length 64).
- No numeric ordering prefixes and no redundant domain echoes inside the slug.
- No filler prefixes listed in `banned_filler_prefixes` of `spec/domains.json`.
- No vendor, model, or harness tokens listed in `banned_vendor_tokens` of
  `spec/domains.json`.
- Globally unique across active skills and planned backlog entries.

## 3. Deterministic-Substitute Rejection Criteria

Reject a prose skill proposal and recommend a standalone script when the core
task can be solved reliably with deterministic code alone:

| Request Type | Decision | Recommended Alternative |
| :--- | :--- | :--- |
| Formatting, whitespace, line-ending, or BOM cleanup | Reject prose skill | Standalone formatting/encoding script |
| Regex extraction, literal find/replace, or sorting | Reject prose skill | Standalone parser or CLI utility |
| JSON/CSV/YAML schema parsing or field counting | Reject prose skill | Deterministic schema validator script |
| Digest/checksum calculation or exact arithmetic | Reject prose skill | Deterministic verifier script |
| Contextual scoping, trade-offs, ambiguity escalation, or qualitative audit | Accept proposal candidate | Portable skill package with fixtures |

A hybrid task may qualify as a skill only if judgment work dominates and
deterministic checks are explicitly delegated to a companion script.

## 4. Issue Template Mapping (`.github/ISSUE_TEMPLATE/skill-proposal.yml`)

Map validated fields directly to URL query parameters for Path A (pre-filled
issue URL) and corresponding fields for Path B (`gh issue create`):

| Query Parameter | Required | Content |
| :--- | :--- | :--- |
| `template` | Yes | Fixed value `skill-proposal.yml` |
| `labels` | Yes | Fixed value `skill-proposal` (quarantine label) |
| `title` | Yes | `[Proposal] <proposed_id>: <concise capability summary>` |
| `proposed_id` | Yes | Validated `<domain>/<subject>-<role>` |
| `job_id` | Yes | Proposed or existing taxonomy key `<domain>.<job_name>` |
| `failure_trace` | Yes | Concrete observed baseline failure or gap reference |
| `use_when` | Yes | Positive trigger boundary phrasing |
| `do_not_use` | Yes | Explicit negative boundary phrasing |
| `package_notes` | No | Optional planned references/scripts, fixtures, and 2x2 matrix notes |

### Path A: Pre-Filled Issue URL (Default)

Construct with percent-encoded query values and catalog `site.repo` metadata:

```text
https://github.com/<owner>/<repo>/issues/new?template=skill-proposal.yml&labels=skill-proposal&title=...&proposed_id=...&job_id=...&failure_trace=...&use_when=...&do_not_use=...&package_notes=...
```

### Path B: Authenticated CLI Command (User Confirmation Required)

Preview with `--dry-run` (or inspect body locally) and wait for explicit user
confirmation before live submission:

```text
gh issue create --repo <owner>/<repo> --label skill-proposal --title "[Proposal] <proposed_id>: <summary>" --body-file <proposal-body.md>
```

Never embed credentials, store personal access tokens, or auto-merge proposals.
