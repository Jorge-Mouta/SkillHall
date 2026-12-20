# Internal Cross-Reference & Ordering Rules

## Slugification Rule (GitHub Flavored Markdown)
- Lowercase heading text, strip punctuation except hyphens and spaces, replace spaces with `-`.
- Repeated identical headings in the same file receive suffixes `-1`, `-2`, etc.

## Ordering Inversion Test
- Phrases like `as proved earlier in Chapter N`, `see above in Chapter N`, or `established in Chapter N` must point to a chapter index `< current_chapter_index`.
- Phrases like `proved later in Chapter N` or `deferred to Chapter N` must point to a chapter index `> current_chapter_index`.
