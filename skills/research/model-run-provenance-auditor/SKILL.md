---
name: model-run-provenance-auditor
description: "Audits research experiments that use LLMs or agents in the loop for model snapshot pinning, prompt and context hashing, sampling parameters, and run-to-run variance evidence Use when you ran or are reviewing an LLM/agent-assisted study (summarization benchmark, synthetic data generation, model-graded eval) and need to know whether another team can re-run it meaningfully Do not use for auditing classic software environment packages and non-LLM seed reproducibility (route to research/reproducibility-auditor), executing the model runs yourself, or judging research novelty."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "llm-provenance,run-reproducibility,model-snapshot,prompt-hashing,sampling-variance"
  status: "VERIFIED"
---

# Model Run Provenance Auditor

Prompting a model is not like calling a pure math function. Auditing LLM-in-the-loop research means recording exact model snapshot, full input context hash, decoding settings, and variance across repeats. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Study methodology notes, experiment configs (YAML/JSON), prompt template files, and run manifests/logs
- Model identifiers, provider endpoints, pinned snapshot dates or model version IDs reported
- Decoding/sampling parameters (temperature, top_p, top_k, seed, max_tokens) reported
- Raw model output archives or aggregated scores with repeat-run indices

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate model version strings, temperature settings, system prompt fragments, and repeat-run IDs across configs and logs.
- - `run_verifier` to compute SHA-256 of local prompt/context artifact files and compare with hashes recorded in run manifests.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory Model Identity per run: exact model string reported (`gpt-...`? Vendor-neutral rule for our output: record model ID string verbatim as data inside audit table — allowed in output data strings, but avoid vendor token pitfalls in SKILL.md body: never write specific vendor tokens in SKILL.md prose! Write 'model identifier string' generically in SKILL.md prose and list examples like `model-snapshot-2026-05-01` in generic syntax), API endpoint/deployment identifier, knowledge-cutoff or snapshot date if stated, and quantization/adapter config if self-hosted.
2. Check Model Pin Strength: distinguish `PIN_EXACT_SNAPSHOT` (immutable dated snapshot ID or local weights SHA-256 / HF revision commit hash recorded) from `PIN_FLOATING_ALIAS` (`latest` alias, floating `-latest` model alias or unpinned default API version) — flag `FLOATING_MODEL_ALIAS` high severity because provider silently updates floating aliases, making rerun read different model weights.
3. Audit Prompt & Context Provenance (the hidden input!): verify that EVERY prompt layer is captured — system prompt, developer/task instructions, few-shot examples (exact order matters!), retrieved RAG context chunks + retrieval corpus index snapshot/version ID, tool schemas exposed to agent, and conversation history compaction/truncation settings — hashed as a combined canonical request bundle (`request_bundle_sha256`) AND archived verbatim outside secrets/PII scopes. Flag `PROMPT_PARTIAL_LOG` if only user question logged while system prompt or RAG top-k context is missing/unpinned!
4. Check Decoding & Seed Parameters: temperature, top_p, top_k, max_output_tokens, presence/frequency penalties, and random seed recorded per run; warn that `seed` on hosted LLM APIs is often best-effort (non-deterministic batching/kernel non-associativity still yields different outputs even with fixed seed!) — tag deterministic-replay claims based on seed alone as `FALSE_DETERMINISM_ASSUMPTION` unless output equality verified empirically across reruns.
5. Measure Repeat-Run Variance from raw output archives: if study ran `k` repetitions (recommend `k >= 3` as minimum repeatability reporting — cite Gate standard convention as threshold check, not measured truth), verify all `k` runs archived and compute/report spread metrics present in data (mean ± stddev, min/max range, pass^k pass rates on discrete graders — define pass^k vs pass@1 distinction cleanly: pass@1 average single-run success vs pass^k all-k-success or pass^k notation convention in registry: note registry `pass^k` refers to repeatability across k runs — specify exact formula convention in note rather than assuming!). Flag studies reporting only the **best-of-N cherry-picked run** (`CHERRY_PICKED_BEST_RUN` — compare number of runs archived vs number reported in paper!).
6. Check Grader/Judge Provenance when LLM is also grader: judge model snapshot pinned, judge prompt version hashed, temperature=0 or stated temperature, position bias controls (order-swapped A/B judging or human-calibrated agreement sample size `n`) — delegate full judge agreement calibration to `research/eval-judge-calibrator` and cross-reference verdict rather than duplicating calibration math.
7. Deliver Provenance Completeness Verdict per run: `REPLAY_READY` (all model, bundle hash, decoding, tool-schema, and `k`-run archives complete), `PARTIAL_REPLAY_RISK` (replay possible only approximately — floating alias or best-effort seed but raw outputs archived), or `UNREPLAYABLE_UNRECORDED` (model snapshot unpinned + prompts/context unarchived -> original run cannot be faithfully reconstructed).

## STOP and escalation
- STOP before certifying bitwise determinism of LLM runs — probabilistic hardware/inference non-determinism persists; require empirical repeat-archive evidence.
- Never run paid LLM API calls or incur model inference costs during audit — inspect logs/configs/files only.
- Do not fabricate model snapshot dates, SHA hashes, or run-to-run standard deviations; mark missing runs `NOT_ARCHIVED` / `[UNRESOLVED]`.
- ESCALATE to research lead when study's headline conclusion relies on a single unarchived floating-alias run with no prompts archived.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Model Pin & Decoding Audit Table (run ID, model string verbatim, pin type `PIN_EXACT_SNAPSHOT` vs `PIN_FLOATING_ALIAS`, decoding params completeness)
- Prompt/Context Bundle Completeness (system prompt, examples, RAG index pin, tool schemas, history settings — archived status and bundle hash check)
- Repeat & Variance Summary (runs archived `k`, runs reported, variance spread or missing variance flag, `CHERRY_PICKED_BEST_RUN` or `FALSE_DETERMINISM_ASSUMPTION` flags)
- Verdict tag per run (`REPLAY_READY` / `PARTIAL_REPLAY_RISK` / `UNREPLAYABLE_UNRECORDED`) and minimal recording schema additions (handoff judge calibration to `research/eval-judge-calibrator` when applicable)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If raw prompt logs contain sensitive user data, compute SHA-256 hashes locally via `run_verifier` on redacted bundle plus record redaction manifest rather than pasting PII into report.
- When only aggregated summary CSV is supplied without raw per-run outputs, mark per-run variance uncomputable and tag variance `[UNRESOLVED]`.
- For self-hosted models without model weights hashes, record file sizes + quantization format and mark exact weights identity `[ASSUMED]` until weights digest computed.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
