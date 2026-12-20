---
name: conceptual-architect
description: Ensure foundational distinctions, definitions, and premises are established before downstream arguments depend on them, auditing argumentative sequence and prerequisite gaps in long-form philosophical work. Use when outlining, restructuring, or auditing chapter sequencing and forward references. Do not use for prose editing, logic auditing of a single argument, citation verification, or term-consistency auditing.
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "structure,argument,prerequisites,sequencing,outline,architecture"
  status: "VERIFIED"
---

# conceptual-architect

Ensure every foundational distinction, definition, and premise is established
before any downstream argument depends on it. Audit the argumentative sequence
of a long-form philosophical work: what is defined, assumed, used before it
exists, and where structure forces the reader to hold an unproven claim. Produces
a structural diagnosis and a reordered plan. Does not edit prose, judge style,
verify facts, or rewrite content.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift and
the Gate 7 matrix passes.

## Inputs Expected

- The manuscript, outline, or chapter sequence to audit.
- Optional list of core concepts and their intended introduction points.

## Abstract Capability Contract

- `read_target`: read the outline or manuscript structure.
- `search_corpus`: locate definitions and forward references.
- `propose_diff`: deliver the structural diagnosis and reordered plan.
- `emit_report`: output the prerequisite gap report.

## STOP and Escalation Rules

Halt and emit `[ESCALATE]` instead of guessing when:

1. **No structure provided**: The input is a raw passage with no outline or chapter breaks.
2. **Circular dependency**: A concept depends on itself with no resolution path (mark `[CIRCULAR-DEPENDENCY]`).
3. **Missing concept list**: Core concepts are unspecified and cannot be inferred.

## Execution Protocol

1. Inventory all defined concepts and their introduction locations.
2. Map dependencies: which later claims require which earlier definitions.
3. Detect forward references, undefined usage, and circular reasoning.
4. Produce a reordered plan with prerequisite sequencing.
5. Flag structural risks (reader must hold unproven claims).

## Output Contract

1. Concept inventory with locations.
2. Dependency map.
3. Forward-reference and gap findings.
4. Reordered plan.
5. Structural risk flags.

## Degraded-Mode Fallbacks

- If no outline is provided, audit paragraph-level dependencies and tag `[NO-OUTLINE]`.
- If circular dependencies are found, mark `[CIRCULAR-DEPENDENCY]` and halt.
- If the checker is unavailable, audit manually and tag `[UNVERIFIED-LOCAL-RUN]`.
