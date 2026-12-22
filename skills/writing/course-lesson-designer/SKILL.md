---
name: course-lesson-designer
description: "Design an accessible lesson sequence with an observable learning objective, examples, practice, formative checks, and adaptation options. Use when the job is to build or revise a lesson from supplied subject matter, audience, and time constraints. Do not use for auditing assessment alignment, designing graded exams, or writing a full multi-session syllabus without a lesson-level job."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "lesson-design,accessibility,formative-assessment,practice,scaffolding,learning-objectives"
  status: "VERIFIED"
---

# Course Lesson Designer

Design a teachable, accessible lesson sequence that connects one objective to practice and evidence of learning. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Topic, audience, and prior knowledge
- Duration, setting, and group or independent format
- Accessibility needs, materials, and tool constraints
- Supplied source content, examples, or misconceptions to teach

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Write one observable learning objective naming the audience, performance, and success criterion; revise vague verbs such as understand or appreciate.
2. Sequence timed beats: activate prior knowledge, model a worked example, guide practice, independent practice, formative check, and closure; keep each beat tied to the objective.
3. Build access supports into each beat, such as plain language, multiple representations, captions or transcripts, large print, keyboard access, and alternative response modes; describe options without claiming legal compliance.
4. Choose examples and non-examples from supplied content and verify claims against the source; flag any content gap instead of inventing facts.
5. Design two or three low-stakes formative checks with observable success criteria and likely misconceptions; separate feedback from grading.
6. Provide adaptation moves for before, during, and after the lesson, including a shortened path that retains access supports and the key check.
7. Produce facilitator and learner-facing directions, materials, and timing; mark assumptions when audience or constraints are missing.

## STOP and escalation

- Stop when the objective, sequence, practice, formative check, and adaptations fit the stated constraints, or assumptions are explicitly marked.
- Stop if source content is unavailable after one request; deliver a provisional outline with placeholders for missing facts.

## Output contract

- Timed lesson plan linking each beat to the objective, materials, and check
- Observable objective and formative-check success criteria
- Access supports and adaptation options embedded in the sequence
- Facilitator and learner instructions plus explicit assumptions and content gaps

## Degraded-mode fallback

- If duration or audience is unspecified, use a clearly labeled 45-minute adult-learner draft and list the assumptions to confirm.
- If accessibility needs are unknown, include baseline options and flag the design for review with learners or access staff.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
