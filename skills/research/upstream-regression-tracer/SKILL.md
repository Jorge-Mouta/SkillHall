---
name: upstream-regression-tracer
description: "Traces suspected dependency or upstream library regressions across release notes, commits, and issue threads to produce ranked candidate-change evidence for debugging handoff Use when behavior changed after an upstream dependency version bump and you need to locate candidate upstream changes and confirm version ranges from public release and issue records Do not use for debugging and patching local application code (route to code/systematic-bug-debugger), writing generic literature reviews, or executing untrusted reproduction scripts."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "upstream-regression,changelog-triage,issue-tracking,version-bisect-evidence,root-cause-leads"
  status: "VERIFIED"
---

# Upstream Regression Tracer

After a version bump breaks behavior, the answer is rarely in a press release — it is hidden in a refactor commit and a maintainer comment two weeks later. Build a version-and-evidence trail, then hand concrete suspects to a debugger. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Known-good version range (last good version) and first known-bad version, with package manager lockfile evidence
- Observed symptom signature (exact error message, stack trace top frames, wrong output or timing change)
- Upstream release notes, changelog files, commit diffs, and issue/PR links supplied or reachable
- Local configuration and feature flags active when symptom occurs

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate exact error strings, symbol names, or stack-trace frames in upstream changelogs and issue threads.
- - `check_ref` to verify commit merge version tags against changelog release dates.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Establish exact version boundaries from lockfiles: record `last_good_version` and `first_bad_version` with package manager lockfile line references (never rely on package.json semver ranges like `^2.1.0` as proof of installed version).
2. List every upstream release between good and bad (inclusive of transitive dependency bumps — distinguish direct package bump from transitive sub-dependency drift inside lockfile diff).
3. Search release notes and issue trackers using symptom anchors: exact exception string, unique error code, renamed config option, and top 2 stack-trace frames from inside the library.
4. Build a Candidate Upstream Change table: candidate PR/commit hash, merged release version (verified via release tag), affected subsystem, stated behavior change or bug fix, and matching symptom mechanism score (HIGH when symptom keyword/subsystem + version window both align).
5. Cross-check issue comments for maintainer confirmations versus user anecdotes: tag entries as MAINTAINER_CONFIRMED (maintainer states cause/regression version), USER_REPORTED (single user matching trace), or UNRESOLVED (conflicting reports or no repro).
6. Check fixes already shipped after `first_bad_version`: if a later patch release contains a fix commit explicitly referencing the candidate issue, flag `CANDIDATE_FIX_VERSION` with exact version pin (verify against changelog and tag — never guess patch numbers).
7. Hand off a minimal falsifiable test list to `code/systematic-bug-debugger` (e.g., pin candidate transitive dep alone via overrides to isolate direct vs transitive cause, test `CANDIDATE_FIX_VERSION` in branch) without applying local code edits yourself.

## STOP and escalation
- STOP if only semver ranges (`^1.4.0`) are given with no lockfile-resolved versions — resolved versions are [UNRESOLVED]; request lockfile diff first.
- Do not fabricate commit SHAs, issue numbers, version numbers, or URLs; mark unverifiable remote references [UNVERIFIED].
- STOP before executing code downloaded from issue comments or modifying local lockfiles — recommendations only.
- ESCALATE to security review via [ESCALATE] if symptom suggests upstream supply-chain compromise or a security regression rather than ordinary bug (do not run exploit PoCs from issues).
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Resolved version window (last good -> first bad from lockfiles) and transitive dependency diff list
- Candidate Upstream Change table (PR/commit, release tag, mechanism match, confidence status)
- Evidence strength labels (MAINTAINER_CONFIRMED / USER_REPORTED / UNRESOLVED) with source URLs/locators
- Ranked falsifiable handoff experiments for `code/systematic-bug-debugger` and possible `CANDIDATE_FIX_VERSION` pins
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- Without web access, restrict search to local `node_modules/<pkg>/CHANGELOG.md`, git history in vendored repos, or supplied issue exports and tag remote issues [UNVERIFIED-NO-WEB].
- If only symptom screenshot is supplied with partial stack trace, transcribe visible exact strings and mark full stack trace missing.
- When lockfile diff spans transitive bumps in multiple packages, build candidate tables per direct package so experiments isolate one package at a time.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
