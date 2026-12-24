---
name: pdf-table-extraction-auditor
description: "Audits extracted PDF tables and paragraphs for reading-order errors, merged-cell misalignment, footnote contamination, and missing page locators before downstream analysis or retrieval Use when converting PDF reports, filings, or statements into tables or text for analysis, spreadsheets, or retrieval and needing evidence that row alignment, reading order, numeric values, and page provenance survived extraction Do not use for auditing Word .docx heading structure or tracked changes (route to writing/document-structure-auditor), spreadsheet formula correctness (route to data/spreadsheet-formula-auditor), PDF redaction verification (route to security/pdf-redaction-verifier), or dataset split hygiene (route to data/ml-dataset-hygiene-auditor)."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "data"
  tags: "pdf-extraction,table-alignment,reading-order,page-provenance,ocr-numerics"
  status: "VERIFIED"
---

# PDF Table Extraction Auditor

Treat every extracted cell as unverified until checked against source page geometry: merged cells, multi-line headers, footnotes, and wrapped values are where PDF extraction silently corrupts data. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Source PDF and the extracted CSV, JSON, or Markdown table or text output
- Extraction tool and mode if known (text layer versus OCR), plus page range
- Target schema or downstream use (analysis, RAG, reporting) and any printed totals or subtotals

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_pages` to pull source PDF text and table geometry per page for comparison.
- - `compare_cells` to diff extracted rows against source page values and coordinates.
- - `render_page` to inspect source page layout visually where text extraction is ambiguous.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Record Extraction Scope: pages, tables, extraction mode (text layer versus OCR), target schema, and downstream use; mark unknown pages `[UNRESOLVED]`.
2. Check Reading Order: verify multi-column layouts and sidebars are not interleaved into table rows and that section order matches source page order; flag `READING_ORDER_ERROR`.
3. Check Headers and Merged Cells: confirm spanning headers, multi-row headers, and merged cells expanded correctly without shifting values into wrong columns; flag `MERGED_CELL_MISALIGNMENT`.
4. Check Row Wrapping and Page Breaks: verify rows that wrap across page breaks or continue onto the next page are joined or explicitly flagged, not split into orphan rows; flag `PAGE_BREAK_SPLIT`.
5. Check Footnotes and Units: verify superscript footnote markers, footnote lines, and unit labels (thousands separators, currency, percent, parenthesized negatives) are not merged into numeric cells; flag `FOOTNOTE_CONTAMINATION` or `UNIT_MISMATCH`.
6. Check Numeric Fidelity and Totals: compare extracted numeric values against source page values; where totals or subtotals exist, recompute them to detect dropped rows or decimal shifts; flag `NUMERIC_MISMATCH` or `TOTAL_RECONCILIATION_FAIL`.
7. Check Page Provenance: confirm every extracted row carries source page number and table or row locator so downstream quotes trace back; missing provenance is `MISSING_PAGE_LOCATOR`.
8. Emit the Audit Receipt: per-table status `PASS` / `FAIL` / `[UNRESOLVED]`, every defect code with page and row evidence, and corrected-row proposals that show original extracted value, source page value, and correction reason without silently fixing numbers.

## STOP and escalation
- STOP before treating extracted numbers as authoritative if totals fail reconciliation or any numeric value differs from the source page.
- Never invent values to fill empty cells or misaligned rows; record `[UNRESOLVED]` with the page reference.
- Do not silently repair rows without listing original extracted value, source page value, and correction reason.
- If source pages are unreadable scans, mark affected tables `[UNRESOLVED]` instead of guessing digits.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Extraction Scope header (pages, tables, mode, downstream use)
- Per-table audit table with defect codes `READING_ORDER_ERROR`, `MERGED_CELL_MISALIGNMENT`, `PAGE_BREAK_SPLIT`, `FOOTNOTE_CONTAMINATION`, `UNIT_MISMATCH`, `NUMERIC_MISMATCH`, `TOTAL_RECONCILIATION_FAIL`, `MISSING_PAGE_LOCATOR`
- Row-level evidence (page, row, extracted value versus source value)
- Final status `PASS` / `FAIL` / `[UNRESOLVED]` and re-extraction recommendation
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If source PDF pages are not supplied, audit only internal consistency and mark source verification `[UNRESOLVED]`.
- If OCR confidence data is unavailable, note that numeric ambiguity is checked against rendered pages where possible and flag unverifiable digits `[UNRESOLVED]`.
- If target schema is not supplied, audit against the extracted table structure and state that downstream schema validation was not performed.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
