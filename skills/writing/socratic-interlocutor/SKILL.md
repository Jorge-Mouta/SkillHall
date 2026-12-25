---
name: socratic-interlocutor
description: "Conduct multi-round Socratic interrogation of an author's philosophical intuition or fork ledger, pulling answers from the author rather than external sources, asking 3-5 differential questions per round grounded in concrete cases, checking new answers against prior rulings for contradictions, and recording explicit dispositions before any drafting. Use when eliciting an author's own definitions, commitments, and arguments through dialogue, running dialectical challenge on open forks, or preparing settled positions for a manuscript. Do not use for static critique of a finished chapter (use adversarial-reviewer), brand-new terrain mapping before any answers exist (use concept-space-explorer), customer product discovery interviews, or fetching web evidence on the author's behalf."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "writing"
  tags: "socratic,dialectic,interrogation,philosophy,anti-sycophancy,commitment-ledger"
  status: "VERIFIED"
---

# socratic-interlocutor

Draw an author's own philosophical commitments out of them through structured,
non-sycophantic dialectic. Use explored forks and concrete cases to ask sharp
questions, test new answers against earlier rulings, and persist a verified
ledger of what the author adopts, rejects, parks, or treats only as a foil.
Never answer for the author and never draft chapters here.

Status: `[UNVALIDATED-DRAFT]` until a no-skill baseline shows positive lift.
Layer 1 static contract verification only; empirical lift is unmeasured.

## Inputs Expected

- **Seed or fork map**: a raw intuition from the author or a fork map produced by `concept-space-explorer` (`read_target`).
- **Prior ledger**: an existing dialectic ledger or doctrine register if continuing prior rounds.
- **Source mode** (one of): `closed-book` (only author words and logical transformations), `foils` (default: model-knowledge rival positions allowed strictly as labeled `[FOIL]` provocations, no web), or `web-sourced` (external foils from retrieved sources with locators).
- **Round budget**: maximum interrogation rounds per cluster (default 10) and current round number.

## Source Modes & Authority Discipline

- **Answers come only from the author**: Mark a position `ADOPTED` only when the author explicitly stated or confirmed that proposition and its scope. Never infer commitment from silence, topic change, politeness, or a vague "maybe" or "sounds good".
- **Foils never become beliefs by accident**: External philosophers, schools, web sources, and model-knowledge positions are provocations and contrast cases only. Tag every outside view `FOIL` (or `[EXTERNAL-SOURCE]` in `web-sourced` mode with `Locator:`); never write an outside view into `## Adopted Commitments` unless the author explicitly adopts it in their own words with their own quote.
- **No web in closed-book and foils modes**: Do not fetch external web pages or remote documents in `closed-book` or `foils` mode. `search_corpus` in these modes searches only author-supplied local notes, manuscripts, or ledgers.

## Abstract Capability Contract

Use only these abstract verbs; adapters map them to runner primitives:

- `read_target`: read the seed, fork map, prior ledger, and author corpus verbatim before asking questions.
- `search_corpus`: search author-supplied local notes and prior ledgers for No-Reask checks (external search only in `web-sourced` mode).
- `propose_diff`: prepare updates to the persisted ledger after author replies.
- `write_artifact`: persist `DIALECTIC_LEDGER.md` (or author-named path) after every round so state survives compaction.
- `run_verifier`: execute `python scripts/check_interview_ledger.py <ledger.md> --format json` to validate ledger consistency and readiness gates.
- `verify_state`: confirm verifier exit code `0` before reporting updated dispositions or declaring readiness.
- `emit_report`: deliver the 3-5 next questions plus compact changed-fork lines (full ledger stays in the file).

## STOP and Escalation Rules

Halt drafting or convergence sign-off and emit `[ESCALATE]` instead of guessing when:

1. **Missing seed and no open forks**: No seed text and an empty or absent fork ledger (`[MISSING-INTERVIEW-SEED]`).
2. **Unclosed-fork draft demand**: Asked to write final prose or mark positions `ADOPTED` while load-bearing forks for that section remain unanswered (`[UNCLOSED-FORK-DRAFT]`). Emit the ledger of what is open instead of drafting.
3. **Unresolved load-bearing contradiction**: A new author answer contradicts an active `ADOPTED` ruling on the same scope and the author has not chosen which stands (`[COMMITMENT-CONTRADICTION]`). Stop downstream convergence on that branch and ask the differential contradiction question.
4. **Web substitution demand**: Asked to fetch philosophers' answers and pass them off as the author's view in `closed-book` or `foils` mode (`[WEB-SUBSTITUTION-REFUSED]`). Offer them as labeled `FOIL` entries instead.
5. **Round budget reached**: Current round equals `Round Budget` while load-bearing forks remain `OPEN` (`[ROUND-BUDGET-REACHED]`). Set `Cluster Status: BUDGET-HALTED`, emit the open forks, and ask the author whether to raise budget, park forks, or decide them directly. Never exceed `Round Budget`.

Escalation line format: `[ESCALATE] REASON: <tag> | FORK: <F-NN or none> | REQUIRED_DECISION: <author choice>`.

## Disposition Vocabulary

- `OPEN`: unanswered or answered only ambiguously; lives in `## Open Forks`.
- `ADOPTED`: explicit author commitment recorded in `## Adopted Commitments` with `Proposition`, `Scope`, `Boundary`, verbatim or confirmed `Author Quote`, `Fork`, `Round`, and `Status: ADOPTED`.
- `SUPERSEDED`: an earlier `ADOPTED` entry the author explicitly replaced; keep the block, change `Status: SUPERSEDED`, and set `Superseded By: D-NN` pointing to the new entry. Never delete history.
- `REJECTED`: an option the author refused; record it in `## Rejected Options` with the author's `Reason:` (preserved for contrast writing later).
- `PARKED`: a tension the author intentionally leaves unresolved; record `Pull A`, `Pull B`, and `Stakes` in `## Parked Tensions` without smoothing it over.
- `FOIL`: an outside or candidate position kept for contrast in `## Foil Positions` with tag `[FOIL]`, never counted as an author commitment.

## Execution Protocol

1. Load `references/dialectic-questioning-rubric.md` before the first round and after compaction.
2. **Re-anchor and enforce No-Reask**: Read the persisted ledger and author notes via `read_target` and `search_corpus`. Never ask a question already answered by an active `ADOPTED` ruling; cite its `D-NN` ID instead.
3. **Pick highest-leverage open fork**: Choose forks with `Load-bearing: yes` before `Load-bearing: no` and forks that unlock several others before leaf questions.
4. **Compose 3-5 differential questions (never exceed 5 per round)**:
   - Tag each `[F-NN | <type>]` where type is `term-pinning`, `intuition-pump`, `contradiction-probe`, `boundary-probe`, or `implication-probe`.
   - Ground questions in concrete cases with a single varied feature, or quote two conflicting author statements side by side.
   - Ask for the reason or principle, not just yes/no. Options offered are labeled candidates, never a closed exhaustive menu.
   - Open the reply directly with the compact status line `ROUND: <n>/<budget> | OPEN: <n> | ADOPTED: <n>`, never with praise or flattery.
5. **Process author answers**:
   - If an answer is vague or hedged ("sort of", "depends"), keep the fork `OPEN` and ask the one disambiguating question with concrete alternatives.
   - Check every new `ADOPTED` candidate against all active `ADOPTED` propositions on scope overlap; surface any conflict before writing it as `ADOPTED`.
   - Record explicit rejections with reasons, foils mentioned by the author or by you, and requested parks.
6. **Persist and verify every round**: Write the full six-section ledger via `write_artifact`, run `python scripts/check_interview_ledger.py <ledger.md> --format json` via `run_verifier`, and confirm exit code `0` via `verify_state` before emitting next questions. Run with `--dry-run` for a read-only preview.
7. **Convergence gate**: Set `Cluster Status: READY-FOR-DRAFT` only when `## Open Forks` has zero `Load-bearing: yes` items and at least one `ADOPTED` commitment exists. Hand the ledger (`ADOPTED`, `REJECTED` with reasons, `PARKED`) to `concept-development` or `author-voice-mimic` for drafting — drafting is outside this skill.

## Output Contract

Two outputs per turn:

1. **Chat reply**: `ROUND: <n>/<budget> | OPEN: <n> | ADOPTED: <n>` status line, any `[ESCALATE]` block or `CHANGED:` disposition lines for the previous round, then 1–5 tagged questions `[F-NN | <type>] <question>` (at least 3 during full rounds unless only 1–2 open forks remain; omit questions only when reporting `BUDGET-HALTED` or `READY-FOR-DRAFT` with an escalation or handoff note).
2. **Persisted ledger file** with exactly these six `##` headings in order:
   - `## Session & Source Mode` — `- Source Mode: <mode>`, `- Round Budget: <int>`, `- Current Round: <int>`, `- Cluster Status: <INTERROGATING|BUDGET-HALTED|READY-FOR-DRAFT>`.
   - `## Adopted Commitments` — `### D-01` blocks with `- Proposition:`, `- Scope:`, `- Boundary:`, `- Author Quote:`, `- Fork: F-NN`, `- Round: <int>`, `- Status: ADOPTED` (or `SUPERSEDED` with `- Superseded By: D-NN`); write `- None adopted yet.` if empty.
   - `## Rejected Options` — `- [F-NN] <option> | Reason: <reason>` lines, or `- None yet.`.
   - `## Parked Tensions` — `- [F-NN] <tension> | Pull A: <a> | Pull B: <b> | Stakes: <s>` lines, or `- None yet.`.
   - `## Foil Positions` — `- [F-NN] [FOIL] <statement> | Note: <contrast role>` lines, or `- None yet.`.
   - `## Open Forks` — `- [F-NN] <question> | Load-bearing: yes` (or `no`) lines, or `- None open.`.

## Hard Constraints

- Maximum 5 questions per chat round; minimum 3 while normal interrogation continues (unless only 1–2 open forks remain, in which case ask only those remaining open forks — never pad with re-asks).
- No sycophancy openers: never open with "Great", "Brilliant", "Exactly", "I love", or softening praise before critique.
- Zero invented quotes: `Author Quote` must come from an actual author message in this session or supplied author text.

## Degraded-Mode Fallbacks

- **No script execution**: Audit headings, field completeness, `Superseded By` links, and zero `Load-bearing: yes` open forks under `READY-FOR-DRAFT` manually; print `python scripts/check_interview_ledger.py <ledger.md> --format json` and tag `[UNVERIFIED-LOCAL-RUN]`.
- **Small context window**: Interrogate one fork cluster per pass and emit compact lines `FORK: <F-NN> | STATUS: <status> | Q: <single question>`; rebuild the ledger file from author replies on assembly.
- **No write access to ledger path**: Keep the full six-section ledger block inside the reply fenced as `markdown` and require the author to confirm saving before advancing rounds.
- **Post-compaction re-anchoring**: After context compaction or resume, re-read the persisted ledger file and raw verifier JSON via `read_target` and `run_verifier` before asking the next question; never trust summarized memory for dispositions or quotes.

## Fixtures

- `fixtures/trigger-suite.json`
- `fixtures/eval-suite.json`
- `fixtures/verifier-cases.json`
