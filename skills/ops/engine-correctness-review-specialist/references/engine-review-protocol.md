# Engine review protocol

Map the actual invocation path and persistence interfaces before reviewing components. Use the same input and revision on both sides of each boundary.

| Dimension | Independent review questions |
| --- | --- |
| state | Does replay reconstruct the same state as snapshot input? Are legal actions, required metadata and terminal states enforced on every path? |
| mathematics | Are units, signs, denominators, normalization, applicability and formula ownership consistent with independently derived expectations? |
| receipts | Does the returned action/value match the chosen candidate and its receipt, including sampling mode, uncertainty and provenance? |
| degradation | Are errors, deadlines, cancellation and fallbacks bounded? Are fallback results identified honestly and invalid input rejected? |
| native | Do the actual loaded native binary, ABI, serialization and source revision agree? Are conversion errors explicit? |
| persistence | Are identity, revision, atomic writes, retries, restore and recovery consistent across the real boundary? |

A scoped review may mark a dimension inapplicable only with an explicit rationale. A scope without runtime evidence remains unknown where static analysis cannot determine behavior. Compare analytical results against independent calculations and known limiting cases, not copies of production formulas. Test legal/illegal and boundary values, normal/degraded paths and alternative callers. Record source spans and actual run evidence without printing sensitive inputs.

## Evidence ledger

Use JSON with nonempty `revision`, `components` (unique `id`, `owner`), `boundaries` (unique `id`, `producer`, `consumer`) and `checks`. Each check has unique `id`, `dimension` from the table, `component`, optional `boundary`, `scenario` (stable scenario identifier), `status` (pass, fail, unknown, not_applicable), `source` (source file and line), `reference` (independent specification/evidence anchor), `expected`, `observed` (JSON values, null when unknown), and `rationale` (required for unknown or not_applicable). A pass/fail must contain both non-null values and anchors; use explicitly normalized comparison values after applying any contract-defined tolerance. Report actual units and tolerances in the reference. All six dimensions and every component and boundary must have applicable checks or explicit justified exclusions. Boundary checks belong to one endpoint. Conflicting checks for the same dimension, component/boundary and scenario require reconciliation. A FAIL or UNKNOWN result never becomes readiness approval because another slice passed.

Severity and impact remain human-reviewed: illegal action, corrupted economic selection, loss of provenance or data corruption can block readiness; uncertainty is a distinct unresolved evidence state. Record minimal reproductions and actual test outputs and never infer real-world performance from structural or fixture verification.
