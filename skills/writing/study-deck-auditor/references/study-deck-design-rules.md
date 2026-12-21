# Study Deck Design & Audit Rules

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Core Defect Rules](#core-defect-rules)
- [Cloze Deletion Syntax Grammar](#cloze-deletion-syntax-grammar)
- [MCQ Validation Rules](#mcq-validation-rules)
- [Atomicity & Split Patterns](#atomicity--split-patterns)
- [Duplicate Detection & Reconciliation](#duplicate-detection--reconciliation)
- [Metadata & Tagging Standards](#metadata--tagging-standards)
- [Input Format Mapping](#input-format-mapping)

## Severity Taxonomy

- **`CRITICAL`** — Blocks import, breaks active recall outright, or leaves an unusable/wrong answer key. Causes exit code `1` in strict mode.
  - `EMPTY_PROMPT`: Front/question/prompt is empty or whitespace-only.
  - `EMPTY_ANSWER`: Back/answer is empty on a non-cloze card.
  - `MALFORMED_CLOZE`: Unclosed, nested, empty, or invalidly indexed `{{cN::...}}` cloze deletion.
  - `MCQ_TOO_FEW_OPTIONS`: Multiple-choice item declares fewer than 2 options.
  - `MCQ_INVALID_ANSWER`: Multiple-choice `answer` is missing or does not resolve to an option.
  - `PLACEHOLDER_TEXT`: Unresolved `TBD`, `TODO`, `FIXME`, `XXX`, or `lorem ipsum` marker in prompt or answer.
- **`MODERATE`** — Degrades spaced-repetition retention or causes interference without breaking parsing.
  - `DUPLICATE_PROMPT`: Exact normalized duplicate prompt across two or more cards.
  - `BLOATED_ANSWER`: Answer exceeds `--max-answer-words` (default `45`), violating minimum information / atomicity.
  - `MCQ_DUPLICATE_OPTIONS`: Multiple-choice item contains duplicate option strings.
- **`MINOR`** — Reduces long-term organization and source traceability.
  - `MISSING_TAGS`: Card lacks `tags`, `topic`, or `source` metadata.

## Core Defect Rules

| Defect | Rule | Remediation |
| :--- | :--- | :--- |
| Empty prompt/answer | Every basic card requires non-empty prompt and answer text | Restore from authoritative notes or escalate if missing |
| Placeholder markers | No `TBD`/`TODO`/`FIXME`/`XXX` in active decks | Replace with verified facts or quarantine card before study |
| Atomicity violation | Answer word count should stay `<= 45` words | Split multi-fact prose into 2+ focused prompt/answer pairs |
| Missing tags | Every card should include at least one topic or source tag | Tag with deck module, concept, and source reference |

## Cloze Deletion Syntax Grammar

Valid Anki-compatible cloze deletion syntax follows:

```text
{{c<positive-int>::<non-empty-answer>}}
{{c<positive-int>::<non-empty-answer>::<optional-hint>}}
```

Common malformed patterns to flag as `CRITICAL`:
- Unclosed opening brace: `The cell powerhouse is {{c1::mitochondria.`
- Stray closing braces: `The cell powerhouse is mitochondria}}.`
- Zero or missing index: `{{c0::TCP}}`, `{{c::TCP}}`, `{{c1:TCP}}`
- Empty answer body: `{{c1::}}`, `{{c1::   }}`, `{{c1::::hint}}`
- Nested cloze inside cloze: `{{c1::outer {{c2::inner}}}}`

Valid multi-cloze examples:
- `HTTP {{c1::401}} indicates unauthenticated; HTTP {{c2::403}} indicates forbidden.`
- `The {{c1::mitochondria::organelle}} generates ATP.`

## MCQ Validation Rules

Every multiple-choice question (detected when an `options` or `choices` field is present) must satisfy:
1. `options` is a list of at least `2` non-empty strings (4 options is typical for exam prep).
2. All options are distinct after trimming and lowercasing.
3. `answer` is present and resolves to exactly one valid option:
   - Exact string match against an option (trimmed, case-sensitive or case-insensitive fallback noted).
   - Valid `0`-based integer index (`0 <= answer < len(options)`) when `answer` is an integer or numeric index field `answer_index`.
   - Avoid multi-answer ambiguity unless the card explicitly marks a multi-select schema (`answers` list with explicit instruction).

## Atomicity & Split Patterns

Long answers cause partial recall ("I remembered 2 of 4 points, do I pass or fail?"), corrupting interval scheduling.

**Before (bloated single card, > 45 words):**
- Front: `Describe TCP three-way handshake, flow control, and congestion control.`
- Back: long paragraph explaining SYN/SYN-ACK/ACK, sliding receive window, and slow start/AIMD.

**After (3 atomic cards):**
1. `What packet sequence establishes a TCP connection?` -> `SYN -> SYN-ACK -> ACK.`
2. `How does TCP prevent a fast sender from overflowing a slow receiver?` -> `Flow control via the advertised receive window (rwnd).`
3. `How does TCP prevent overwhelming intermediate network routers?` -> `Congestion control via congestion window (cwnd), slow start, and AIMD.`

## Duplicate Detection & Reconciliation

Normalize prompts before comparison by stripping outer whitespace, collapsing internal runs of whitespace to a single space, and lowercasing.

- **Exact duplicate with identical answer:** Propose keeping one card and merging unique tags.
- **Exact duplicate with conflicting answer:** Never delete silently; flag for review so the incorrect or outdated fact is corrected.

## Metadata & Tagging Standards

Useful tag hierarchies remain short and filterable:
- Domain/topic: `networking::tcp`, `biology::cell`
- Source pointer: `src::rfc9293`, `ch04`
- Card style (optional): `cloze`, `mcq`, `definition`

## Input Format Mapping

### CSV / TSV Header Aliases (case-insensitive)
- Prompt: `front`, `question`, `prompt`, `text`, `q`
- Answer: `back`, `answer`, `a`, `extra`
- Options: `options`, `choices` (pipe `|` or semicolon `;` separated in CSV/TSV)
- Tags: `tags`, `tag`, `topic`, `source`, `deck`
- Type: `type`, `card_type`, `note_type`

Headerless 2-column or 3-column CSV/TSV files map positionally to `(front, back)` or `(front, back, tags)`.

### JSON Shapes
- Top-level array of card objects: `[ { "front": "...", "back": "..." } ]`
- Wrapper object with array under `cards`, `items`, `questions`, or `flashcards`.
