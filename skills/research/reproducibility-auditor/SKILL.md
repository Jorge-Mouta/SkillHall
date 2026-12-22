---
name: reproducibility-auditor
description: "Audit a supplied reproducibility package for data provenance, runtime constraints, environment versions, random seeds, commands, outputs, and missing dependencies, separating supported claims from unverified ones. Use when the job is to determine what the supplied artifacts can and cannot establish without inventing rerun evidence. Do not use for executing a new study, cleaning data, debugging code, or certifying full computational reproducibility from missing materials."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "reproducibility,audit,data-provenance,environment-versions,random-seeds,dependency-review"
  status: "VERIFIED"
---

# Reproducibility Auditor

Produce an evidence-bounded audit of what a supplied package supports and where reproducibility is blocked. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs

- Package file inventory or manifest
- README, run instructions, dependency list, and environment or version files
- Data provenance notes, access constraints, and any checksums or dataset versions
- Supplied logs, outputs, and any prior rerun evidence

## Abstract Capability Contract

- `read_target` to inspect the supplied brief, source artifacts and binding constraints.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to preserve provenance, distinguish observations from assumptions, and confirm the requested output against its constraints.
- `emit_report` to deliver the decisions, findings or proposed work with evidence and next action.

## Execution protocol

1. Inventory every supplied artifact against the claimed pipeline stages; mark absent files, commands, environment files, seeds, and outputs as missing rather than assumed.
2. Trace each input dataset to its supplied provenance, access or use constraint, version or checksum, and transformation; do not infer lawful access, identity, or preprocessing that the artifacts do not show.
3. Compare declared dependencies, environment versions, runtime constraints, and random seeds with the actual commands and scripts; flag unpinned versions, version conflicts, and nondeterministic steps.
4. Walk commands from the normal entry point through intermediate files to declared outputs, checking order, path assumptions, and whether each output is produced or only mentioned.
5. Evaluate supplied logs or prior rerun evidence only for the claims they directly support; state that no fresh rerun was performed and treat missing dependencies as unresolved.
6. Classify each finding as blocking, material, or informational, and cite the exact supplied artifact, quote, or absent item that supports it.
7. Issue a provisional verdict with limits and minimal remediation; never convert missing evidence into a successful reproduction claim.

## STOP and escalation

- Stop when every claimed stage has a provenance, environment, command, seed, dependency, and output disposition, or is explicitly marked unverifiable.
- Stop after one bounded pass when missing artifacts prevent further verification; issue a provisional report with the gaps listed.

## Output contract

- Findings list with artifact or claim, supplied evidence, status, and severity
- Explicit verdict at package and stage levels: supported, partially supported, unsupported, or unverified
- Missing-dependency and missing-evidence list with minimal remediation
- Limits statement distinguishing supplied prior logs from any fresh rerun, and confirming that no fresh rerun was performed

## Degraded-mode fallback

- If runtime files are missing, audit from the manifest or README and label environment findings provisional.
- If provenance is unavailable, report it as unverifiable and state the minimum evidence needed instead of guessing a source.
- If an artifact, test or measurement is unavailable, state that evidence is pending; do not claim a live or empirical result.
- After lost session context, re-read the supplied source and current decisions before continuing when a workflow is stateful.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
