# Canonical Sweep Record Schema

## Mandatory Metadata Fields
- `Sweep-ID`: `SWEEP-NNN` (unique across the sweep directory)
- `Date`: ISO `YYYY-MM-DD`
- `Scope`: exact file path(s) and line range(s) read
- `Pass-Type`: `structural` | `technical` | `doctrinal` | `consistency` | `repair`
- `Status`: `OPEN` | `CLOSED`

## Mandatory Sections (In Exact Order)
1. `## Findings` — concrete defects with `Severity` (`BLOCKER`, `MAJOR`, `MINOR`) and `file:line` locator.
2. `## What's Good` — concrete `file:line` preservation anchors.
3. `## What's Missing` — specific structural, empirical, or logical omissions.
4. `## Flags for the Author` — `[AUTHOR-FLAG]` items tagged `[CORPUS-CHECKED: 0 HITS]` (or `None`).
