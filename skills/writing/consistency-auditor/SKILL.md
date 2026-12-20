---
name: consistency-auditor
description: Audit a long-form manuscript for term drift, contradictions, repetition, and broken internal references. Use when checking chapter callbacks, section anchors, self-quotes, or terminology consistency. Do not use for rewriting prose, reordering sections, or judging logic.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "consistency,references,audit,manuscript,terminology"
  status: "VERIFIED"
---

# consistency-auditor

Keep a long-form work coherent across chapters. Track canonical definitions,
specialised terminology, and core commitments; flag semantic drift,
contradiction, and unintentional repetition. Audit every internal citation and
callback to confirm the target exists and says what the text claims. This skill
does not rewrite, reorder, or judge style.

## Inputs Expected

- The manuscript or files under review.
- The book bible of canonical definitions and settled positions, or a request to
  build it from the earliest authoritative statement of each term.
- Every internal reference with its target.
- The rule for canonical precedence when two passages disagree (default: the
  later, more developed statement; ask the author if unclear).

## Execution Protocol

1. Load `references/equivocation-taxonomy.md` when auditing multi-chapter conceptual shifts, and run `python scripts/check_term_drift.py <target-dir> --format json` when local script execution is available to index candidate terms and definition sites.
2. Build the term table: canonical definition, first definition location, and
   every later use with match status.
2. Flag `[DRIFT]` where a term's meaning shifts, two terms name one concept, or
   one term names two concepts.
3. Flag `[CRITICAL]` where two passages assert incompatible positions. Quote
   both with locations; do not resolve.
4. Flag `[DRIFT]` where the same argument repeats without development.
   Distinguish deliberate return from accidental duplicate.
5. Verify every internal reference: target exists, is numbered correctly, and
   says what the source claims. Flag `[BROKEN-REF]` otherwise.
6. Verify cross-reference direction: forward references name their target;
   backward references point to a real earlier passage.
7. List core commitments and flag any passage that quietly violates one.
8. Verify counts, dates, and enumerated lists agree across locations.
9. Update the bible with newly defined terms or settled positions.

## STOP and Escalation Rules

- `STOP` if the manuscript or reference target cannot be read.
- `ESCALATE` if canonical precedence is ambiguous and the author has not ruled.
- Never resolve a contradiction by choosing a side; present both passages.
- Never silently fix a broken reference; report it with the correct target.

## Output Contract

```markdown
## Consistency audit - <scope>

### Term table
| Term | Canonical definition | First defined | Drift? | Locations |

### Contradictions
| Severity | Passage A | Passage B | Nature of conflict | Ruling needed |

### Broken or inaccurate references
| Reference | Claims | Target says | Status |

### Repetition
| Passage | Duplicates | Deliberate return? |

### Bible update
- term - definition - source
```

Severity tags: `[CRITICAL]` contradiction, `[DRIFT]` semantic shift or duplicate,
`[BROKEN-REF]` missing or misquoted target.

## Degraded-Mode Fallbacks

- If tables fail, emit plain tagged lines:
  `FINDING: <severity> | LOCATION: <loc> | DETAIL: <text>`
- If the manuscript is too large, audit one chapter per pass and merge the
  term table at the end.
- If a target file is inaccessible, emit `[UNVERIFIED-REF]` instead of guessing.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/seeded-contradiction.md`
- `fixtures/broken-internal-ref.md`
- `fixtures/expected.json`
