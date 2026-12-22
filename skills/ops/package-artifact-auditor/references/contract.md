# Contract: package-artifact-auditor

Layer 1 only; empirical Gate 7 deferred. No empirical evaluation is claimed. The audit is offline, read-only, stdlib-only, and never extracts, imports, executes, writes, reads environment variables, or uses network.

## Input
`--input` JSON fields:
- `archive` (required string): safe relative filename beside input JSON.
- `kind` (required): `npm` or `wheel`.
- `expected_version` (required string).
- `required_files` (optional array of exact archive member paths).
- `expected_name` (optional string).
Fixture-only fields are `archive_entries` and `auto_record`; they are not production input.

## Output and exit
Emit one JSON object: `{"status":"PASS|FAIL|WARN|ERROR","findings":[{"kind":"distinct-rule","record":...}]}`. `kind` is a distinct rule; findings retain each affected record. Precedence ERROR > FAIL > WARN > PASS. Exit PASS 0, WARN 0, FAIL 1, ERROR 2. ERROR covers inaccessible data, malformed archive, and caps. WARN covers manual or unverified knowledge.

## Read and safety rules
No extraction or package import. Allow regular files and directories; reject links and other nonregular entries. Reject absolute paths, drive prefixes, backslashes, empty/dot/dotdot segments, traversal, and case-folded duplicate names. Caps: 4096 members, 2 MiB per read, 16 MiB total read. Report inaccessible or capped data. Check reference targets stay inside the package and exist.

## npm .tgz
Read `package/package.json`; validate supplied name and version, required files, every explicit `bin` target (string or object), and `main` only when explicitly present. Explicit `main` is checked against common local file/index candidates; unresolved Node resolution gets WARN `main-target-unverified`. When absent, the verifier leaves the default main resolution unchecked. `exports` resolution is manual (WARN `manual-exports` when present). Directory-based bin declarations require manual review (WARN `manual-bin-directory`). Registry release status remains outside the archive audit. Relevant manifest fields are fixed by the cited npm package-json documentation; packed contents follow npm-pack.

## wheel .whl
Wheel is a ZIP. Require exactly one root `.dist-info` with `METADATA`, `WHEEL`, `RECORD`. Verify supplied name/version from METADATA. RECORD lists every archive file except RECORD and deprecated signature files (`RECORD.jws`, `RECORD.p7s`), with hash and size; special RECORD row has empty hash and size. SHA256 is the supported verification subset: verify SHA256 and sizes. Other approved strong algorithms are WARN `unverified-hash`, not invalid; md5/sha1/sha224 are FAIL `weak-hash`. Missing/extra/bad rows or sizes are FAIL `record-mismatch`. Parse `entry_points.txt` console_scripts as `module:function`; check static candidates `module.py` and `module/__init__.py` at root and wheel purelib/platlib data paths. A missing static candidate is WARN `entrypoint-module-unverified` because native modules or dependencies can supply it. Runtime importability is unknown (WARN `manual-runtime-import`).

## Fixtures
`fixtures/cases.json` is an array of cases. Each case has `input`, expected `status`, expected `kind` (or null), and, when an actual archive is needed, top-level `archive_entries` mapping member names to text. For wheel cases, top-level `auto_record: true` asks the fixture runner to synthesize `RECORD` hashes and sizes for supplied entries; use `auto_record: false` with an explicit corrupt `RECORD` for negatives. Omit `archive_entries` for missing/malformed cases. No other fixture generation schema is allowed. Tests create and read actual archive contents only; do not conflate supply security with inventory.

## Primary facts
- Wheel format: https://packaging.python.org/en/latest/specifications/binary-distribution-format/
- Entry points: https://packaging.python.org/en/latest/specifications/entry-points/
- npm package.json: https://docs.npmjs.com/cli/v11/configuring-npm/package-json/
- npm pack: https://docs.npmjs.com/cli/v11/commands/npm-pack/