---
name: package-artifact-auditor
description: "Use when auditing an actual offline npm .tgz or Python .whl archive for version, required files, safe member paths, explicit npm bin/main targets, wheel RECORD integrity, and console-script module candidates. Do not use for registry release checks, CVE or supply-chain scanning, building, signing or publishing packages, installed-environment inventory, or runtime import tests."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "ops"
  tags: "npm, wheel, tgz, whl, archive, audit, read-only, ops"
  status: "VERIFIED"
---

# package-artifact-auditor

Layer 1 only. Empirical Gate 7 is deferred; this package makes no empirical evaluation claim. Audit actual archive contents, not installed environments. Do not conflate package supply security with inventory.

## Scope
Offline read-only audit of an actual npm .tgz or Python .whl: archive safety, version, required files, explicit entrypoint targets, and declared wheel integrity. Read archives without extracting or importing package code. No exec, subprocess, network, environment reads, or file writes.

## Inputs
`--input` points to JSON:
`{"archive":"name.tgz","kind":"npm|wheel","expected_version":"1.2.3","required_files":["package/package.json"],"expected_name":"optional"}`
`archive` is a safe relative filename beside the input JSON. `required_files` are exact archive member paths. Fixture-only `archive_entries` and `auto_record` are described in references/contract.md and `fixtures/cases.json`.

## Operations
- `read_target`: parse and validate input JSON; reject unsafe archive paths or bad kind.
- `check_ref`: resolve declared npm `bin`/`main` or static wheel module candidates inside the archive; report missing or escaping targets.
- `run_verifier`: choose tgz or wheel reader, enforce caps, then verify.
- `verify_state`: check required files plus npm or wheel rules; collect distinct-rule findings.
- `emit_report`: print one JSON object and map status to exit code.

## Procedure
1. Run `python scripts/audit.py --input INPUT.json --format json` (add `--dry-run` if requested; it remains read-only).
2. `read_target`; on failure emit ERROR with `inaccessible-data` and exit 2.
3. Open the archive read-only. Reject absolute, drive, backslash, traversal, duplicate, nonregular/link entries, and unsafe target paths. Cap members at 4096, per-read at 2 MiB, total read at 16 MiB. Report inaccessible or capped data as ERROR.
4. npm: read `package/package.json`; check supplied name/version, required files, explicit `bin` targets, and `main` only when present. Explicit `main` is checked against common local file/index candidates; unresolved Node resolution gets WARN `main-target-unverified`. When absent, the verifier leaves the default main resolution unchecked. `exports` resolution and registry release status are manual checks; emit WARN `manual-exports` when exports is present ; registry status remains outside this audit.
5. wheel: require exactly one root `.dist-info` with `METADATA`, `WHEEL`, `RECORD`; check supplied name/version; verify every non-RECORD/non-signature file has a row, matching size and SHA256, plus the special empty RECORD row. SHA256 is the supported subset; other approved strong algorithms are WARN `unverified-hash`, not invalid; md5/sha1/sha224 are FAIL `weak-hash`.
6. Parse `entry_points.txt` console_scripts as `module:function`; check static candidates `module.py` or `module/__init__.py` at root and wheel purelib/platlib data paths. A missing static candidate is WARN `entrypoint-module-unverified` because native modules or dependencies can supply it. Runtime importability is unknown (WARN `manual-runtime-import`).
7. `emit_report`: one JSON object, findings by member and rule kind. Exit 0 PASS/WARN, 1 FAIL, 2 ERROR.

## STOP escalation
Stop and report instead of guessing when: the archive is missing, malformed, encrypted, truncated, over cap, or unreadable; multiple/missing `.dist-info`; required files or metadata are absent; a target escapes the package; or the user asks for registry checks, network access, extraction, execution, import tests, writes, or supply-chain/CVE conclusions. Use ERROR for inaccessible/malformed/limit states; use WARN for manual unknowns. Do not invent PASS.

## Output contract
Exactly one JSON object:
`{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"distinct-rule","record":{...}}]}`
Status precedence: ERROR > FAIL > WARN > PASS. Exit: PASS 0, WARN 0, FAIL 1, ERROR 2. Full rules and finding kinds are in `references/contract.md`.

## Degraded-mode fallback
If the archive cannot be read, return ERROR `inaccessible-data` or `malformed-archive`; do not extract, install, fetch, or inspect adjacent environments. If a check requires runtime or network knowledge, keep the archive result and add the documented WARN/manual finding. Never downgrade a hard failure to PASS. If the script cannot run, stop and escalate rather than replacing archive verification with assumptions.

## Files
- references/contract.md
- scripts/audit.py
- fixtures/cases.json
- fixtures/trigger-suite.json
- fixtures/eval-suite.json

## Primary sources
- https://packaging.python.org/en/latest/specifications/binary-distribution-format/
- https://packaging.python.org/en/latest/specifications/entry-points/
- https://docs.npmjs.com/cli/v11/configuring-npm/package-json/
- https://docs.npmjs.com/cli/v11/commands/npm-pack/