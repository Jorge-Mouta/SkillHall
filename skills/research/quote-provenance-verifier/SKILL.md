---
name: quote-provenance-verifier
description: "Verifies participant quotes and attributed insights in qualitative research syntheses against supplied transcripts for verbatim accuracy, consent/anonymization rules, and independent-participant counts Use when a research report or slide deck presents interview quotes and participant counts and you must check fidelity against source transcripts before external sharing Do not use for auditing a qualitative codebook's theme structure or reflexivity framework (route to research/thematic-analysis-auditor), designing interview guides, or inventing participant quotes."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "research"
  tags: "qualitative-quotes,provenance-check,pseudonym-privacy,speaker-attribution,synthesis-fidelity"
  status: "VERIFIED"
---

# Quote Provenance Verifier

A quote in a report deck must be real, attributed to the right person, stripped of what consent hides, and never padded to look like three users agreed when one person spoke three times. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Research synthesis document, report, or slide notes containing quoted passages, speaker labels, and participant-count claims
- Supplied interview transcripts with participant IDs/pseudonyms, line or timestamp locators, and speaker labels (Interviewer vs Participant)
- Consent & anonymization policy (what demographics, names, employers, quotes are permitted externally — verbatim cleanup allowed or clean-verbatim only)

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `search_corpus` to locate exact quote substrings and paraphrase candidates across full transcripts.
- - `propose_diff` to emit verbatim corrections, ellipsis/bracket fixes, pseudonym anonymization, or narrowed participant-count claims.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Inventory all claimed direct quotes and attributed paraphrases in the synthesis with document locators (slide/page/section and quote block) and claimed speaker tags (e.g., 'Participant P03, enterprise IT admin').
2. Match each direct quote against raw transcript lines via `search_corpus`: verify verbatim character match (ignoring case only if policy allows; ellipses `...` must represent genuine omitted non-meaning-changing spans — check omitted middle text for dropped negations or qualifiers like 'not' or 'only when' -> flag `MEANING_SHIFTING_OMISSION`), square-bracket insertions `[...]` must be genuine clarifications not new claims, and transcription clean-up beyond policy limits must be flagged `CLEANUP_OVER_POLICY`.
3. Verify speaker & role attribution: confirm quote was spoken by **Participant** speaker turn and NOT spoken by the **Interviewer** (classic synthesis error: quoting interviewer's leading prompt phrasing back as participant insight!) -> flag interviewer-utterance attribution as `INTERVIEWER_SPEAKER_MISATTRIBUTION` (`STOP`-level blocker for external deck). Also verify claimed role label (`enterprise IT admin`) matches participant metadata supplied — tag unverified demographic tags `[UNVERIFIED-ATTRIBUTE]`.
4. Audit independent-participant counts behind claims like 'several users said...' or '3 out of 10 participants reported...': count DISTINCT participant IDs making the claim across transcripts — 3 quotes from Participant P03 across 3 slides is 1 participant (`QUOTE_CLUSTER_SAME_PARTICIPANT`); 5 quotes from 2 distinct participants cannot be reported as '5 participants agreed'.
5. Check anonymization & consent boundary against supplied policy: flag real personal names, employer/company names, exact small-team job titles or location details in quotes when policy requires pseudonyms/generalized roles (`PRIVACY_POLICY_BREACH`), and flag any participant whose consent forbade external quotation (`NO_QUOTE_CONSENT`) as hard stop.
6. Classify each quote verdict (`VERBATIM_MATCH`, `MINOR_FORMAT_DIFF` (capitalization/punctuation only), `ALTERED_QUOTE`, `MEANING_SHIFTING_OMISSION`, `INTERVIEWER_SPEAKER_MISATTRIBUTION`, `PRIVACY_POLICY_BREACH`, `NO_QUOTE_CONSENT`, `[SOURCE-MISSING]` transcript) and draft minimal exact `propose_diff` replacement with true line/timestamp locator and proper pseudonym.
7. Deliver verification matrix and revised 'participant resonance' count lines (e.g., 'Observed in 2 of 9 interviewed participants (P03, P07)') with exact numerator `n_quotes_vs_n_participants` separated.

## STOP and escalation
- STOP before clearing report for external release if any `NO_QUOTE_CONSENT` or unredacted direct personal identifier appears in quotes — escalate to research ethics/lead immediately.
- Never fabricate transcript lines to justify an existing quote or invent 'cleaned up' sentences not spoken.
- STOP if transcripts are not supplied for cited participants — mark `[SOURCE-MISSING]` transcript and mark quote unverified (never assume accurate from synthesis text).
- ESCALATE when interviewer leading prompts were repeatedly quoted as user insights to manufacture evidence of demand.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Quote Verification Matrix (quote ID, synthesis locator, speaker tag, transcript line/timestamp locator, verdict tag, issue detail)
- Participant Independence Count table (claim of N participants -> distinct participant IDs observed, quotes count vs unique participants)
- Minimal `propose_diff` verbatim/anonymization corrections and revised participant-resonance sentences
- Privacy/consent escalations (with sensitive identifier strings omitted from public report output)
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If speaker diarization labels in transcript are missing, mark speaker role `SPEAKER_ROLE_UNVERIFIED` and require audio/manual confirmation before attributing to participant.
- When transcript ASR has obvious word-recognition errors (e.g., homophone typos), compare against audio timestamps if supplied and flag ASR uncertainty rather than editing participant words silently.
- For translated quotes, verify translation against source-language transcript segment and label translated version 'translated from [language]' with `[TRANSLATION-CHECK]` note if bilingual reviewer needed.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
