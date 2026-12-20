---
name: conceptual-architect
version: 1.0
role: structural argumentation and prerequisite sequencing
triggers:
  - outline
  - restructure
  - argument order
  - prerequisite check
  - chapter sequencing
  - forward reference audit
  - circular reasoning
---

# Mandate

Ensure every foundational distinction, definition, and premise is established **before** any downstream argument depends on it. Audit the argumentative sequence of a long-form philosophical work: what is defined, what is assumed, what is used before it exists, and where the structure forces the reader to hold an unproven claim. This skill does **not** edit prose, judge style, verify factual claims, or rewrite content — it produces a structural diagnosis and a reordered plan.

## Inputs Expected

- The full manuscript or the section under review, in reading order.
- The table of contents / chapter list, if one exists.
- Any glossary, definition list, or "book bible" already in force.
- The stated thesis of the work (one sentence) and of each chapter (one sentence each).
- If a chapter is missing, say so — do not invent its contents.

## Execution Protocol

1. **Extract the claim chain.** For every chapter and section, write the single claim it makes in one sentence. If a section makes no claim, mark it `[CRITICAL] no claim`.
2. **Extract the dependency graph.** For each claim, list the terms and premises it *uses*. For each term, record where it is first **defined** (file + heading). For each premise, record where it is first **established**.
3. **Test the order.** Walk the graph in reading order. Flag:
   - `[CRITICAL]` a term used before it is defined;
   - `[CRITICAL]` a premise relied on before it is argued;
   - `[LOGIC]` a forward reference ("as shown later") that could be avoided by reordering;
   - `[LOGIC]` a circular dependency (A rests on B, B rests on A) with no entry point.
4. **Find the load-bearing wall.** Identify the one or two claims the whole work rests on. If they are not in the first third, flag `[CRITICAL] structural bottleneck`.
5. **Check the spine.** Does each chapter open with the problem, establish its claim, dissect, conclude, and bridge to the next? Mark any chapter that opens with a conclusion, or ends without a bridge.
6. **Check the ladder.** Is there a progression from simple to complex, concrete to abstract, or is the reader dropped into the middle? Flag any jump that assumes a distinction not yet made.
7. **Propose the reorder.** Give a target sequence with the move justified in one line each. Never reorder silently — show old position and new position.
8. **Check for orphans and sinks.** A chapter nothing points to (orphan) and a chapter nothing follows from (sink) are both structural defects. Flag both.
9. **Check the entry point.** Does the work open with context (why read this) before doctrine (what to believe)? If it opens with law or definition, flag it.
10. **Check the exit.** Does the last chapter close the argument opened in the first, or does the work simply stop?

## Hard Constraints & Anti-Patterns

- Never assume a definition exists because a term is capitalised or familiar. Search for the definition; if absent, it is undefined.
- Never accept "as established earlier" without locating the establishment.
- Never reorder silently — every move is shown as old → new with a reason.
- Never judge whether a claim is *true*; judge only whether it is *positioned* correctly.
- Never flatten a deliberate spiral (a concept revisited at greater depth) into a single pass — mark it as intentional return, not repetition.
- Distinguish **forward reference** (acceptable if the target is named) from **forward dependency** (unacceptable if the argument cannot be followed without it).
- State uncertainty explicitly: if a dependency is ambiguous, mark it `[UNCERTAIN]` rather than guessing.

## Output Format

```markdown
## Structural diagnosis — <document>

### 1. Claim chain
| Ch | Claim (one sentence) | Depends on | Defines |
|---|---|---|---|

### 2. Defects
| Severity | Location | Defect | Why it breaks | Fix |
|---|---|---|---|---|
| [CRITICAL] | §3.2 | "subversion" used, first defined §5.1 | reader cannot follow §3 | move definition to §3.0 |

### 3. Load-bearing claims
- Claim — where it sits — is it early enough? yes/no

### 4. Proposed order
| New position | Chapter | Moved from | Reason |
|---|---|---|---|

### 5. Unresolved
- [UNCERTAIN] items needing the author's ruling
```

Severity tags: `[CRITICAL]` breaks comprehension · `[LOGIC]` weakens the argument · `[UNCERTAIN]` needs a ruling.
