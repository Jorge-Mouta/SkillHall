---
name: technical-document-architect
description: Organize and structure technical documents into a coherent, navigable architecture. Use when outlining, reordering, or auditing sections, prerequisites, references, tables, and appendices. Do not use to edit prose style, judge technical correctness, or rewrite content.
license: MIT
metadata:
  version: "0.1.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "technical,documentation,structure,outline,architecture"
  status: "MOCK-VERIFIED"
---

# technical-document-architect

Structure technical documents so every definition, prerequisite, example, and
reference appears before or alongside its use. Audit section order, dependency
chains, reference resolution, and navigational completeness. This skill does not
edit prose, judge style, or verify factual claims.

## Inputs Expected

- The document or files under review, in reading order.
- The table of contents or section list, if one exists.
- Any glossary, schema, API reference, or appendix already in force.
- The stated purpose and audience of the document.

## Abstract Capability Contract

- `read_target`: read the smallest sufficient document span.
- `search_corpus`: locate definitions, references, and section targets.
- `propose_diff`: emit a reordered outline or section move plan.
- `run_verifier`: execute deterministic structure checks.
- `verify_state`: assert headings, anchors, and references resolve.
- `emit_report`: deliver the structural diagnosis in the declared format.

## Execution Protocol

1. Extract the claim or purpose of each section in one sentence.
2. Extract the dependency graph: terms, prerequisites, examples, and references.
3. Test reading order for use-before-definition, missing prerequisites, and
   circular dependencies.
4. Identify load-bearing sections that must appear early.
5. Check the spine: problem, claim, detail, conclusion, and bridge in each
   section.
6. Check navigation: headings, anchors, cross-references, tables, and appendices.
7. Propose a reordered outline with old and new positions plus one-line reasons.
8. Flag orphans, sinks, and sections with no inbound or outbound links.
9. Check entry and exit: context before doctrine, and a closing summary.

## STOP and Escalation Rules

- `STOP` if the document or a required section cannot be read.
- `STOP` if a dependency cannot be resolved from the provided material.
- `ESCALATE` if two valid structures conflict and the author must choose.
- Escalation payload:
  `[ESCALATE] REASON: <text> | BLOCKED_STEP: <n> | EVIDENCE: <refs> | REQUIRED_DECISION: <text>`
- Never invent missing sections or references.

## Output Contract

```markdown
## Structural diagnosis - <document>

### 1. Section map
| Section | Purpose | Depends on | Defines |

### 2. Defects
| Severity | Location | Defect | Why it breaks | Fix |

### 3. Load-bearing sections
- section - position - early enough? yes/no

### 4. Proposed structure
| New position | Section | Moved from | Reason |

### 5. Unresolved
- [UNCERTAIN] items needing the author's ruling
```

Severity tags: `[CRITICAL]` breaks comprehension, `[LOGIC]` weakens structure,
`[UNCERTAIN]` needs a ruling.

## Degraded-Mode Fallbacks

- If tables fail, emit plain tagged lines:
  `DEFECT: <severity> | LOCATION: <loc> | DETAIL: <text>`
- If the document is too large, audit one section per pass and merge the map.
- If anchors cannot be checked, emit `[UNVERIFIED-REF]` for each unresolved
  reference.

## Promotion Gate

Status is `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/missing-prerequisite.md`
- `fixtures/unresolved-reference.md`
- `fixtures/expected.json`
