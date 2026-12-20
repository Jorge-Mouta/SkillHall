# Doctrine Register Schema & Supersession Rules

## Canonical Markdown Entry Format
```markdown
### DR-001 | Short Canonical Topic Title
- **Status:** ACTIVE
- **Date:** 2026-12-20
- **Source:** chapters/ch02.md:44
- **Ruling:** One crisp, falsifiable doctrinal commitment.
- **Supersedes:** None
```

## Invariants
1. **Written once:** Only one `ACTIVE` entry may govern a given topic; replacing a ruling requires setting the old entry to `SUPERSEDED (by DR-NNN)` and linking `Supersedes: DR-XXX` on the new entry.
2. **Mandatory provenance:** Every entry must carry a valid `Source` path (existing in the corpus) and an ISO `YYYY-MM-DD` `Date`.
3. **Corpus-first question gate:** Every open question intended for the author must carry a search receipt proving neither the register nor the corpus already answers it.
