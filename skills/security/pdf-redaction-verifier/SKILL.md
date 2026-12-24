---
name: pdf-redaction-verifier
description: "Verifies that PDF redactions are real removals rather than cosmetic overlays, checking extractable text, hidden OCR layers, annotations, attachments, and metadata for leaked content Use when reviewing a redacted PDF before public release, filing, or disclosure and needing evidence that covered text is not still extractable, selectable, searchable, or recoverable from PDF object layers Do not use for scrubbing personal data from repositories, screenshots, or archives (route to security/personal-data-scrubber), general PII inventories (route to security/privacy-pii-auditor), fact-checking notice wording (route to security/breach-notice-fact-checker), or giving legal advice on disclosure obligations."
license: MIT
metadata:
  version: "1.0.0"
  spec: "agentskills.io/v1"
  category: "security"
  tags: "pdf-redaction,object-layer-audit,ocr-leak,metadata-leak,disclosure-safety"
  status: "VERIFIED"
---

# PDF Redaction Verifier

Treat visible black boxes as untrusted until extraction proves the underlying text, OCR layer, annotations, attachments, and metadata are gone; audit the actual PDF objects, not the rendered page. Layer 1 static contract verification only. Empirical effectiveness is unmeasured.

## Inputs
- Redacted PDF file and the intended redaction scope (terms, fields, or regions per page)
- Original pre-redaction source if available, plus page range to audit
- Release context and whether flattening or rasterization is allowed as a remediation method

## Abstract Capability Contract
- `read_target` to inspect the supplied source artifacts, briefs, or evidence within scope.
- `list_workspace` to enumerate supplied files and reference ledgers relevant to the task.
- - `extract_text` to pull text per page from the visible text layer, OCR layer, annotations, and metadata for comparison against redacted terms.
- - `inspect_objects` to inspect PDF object layers, XObjects, annotations, attachments, outlines, and incremental revisions.
- - `render_page` to compare rendered pages against extracted text so overlays and true removals can be distinguished.
- `run_verifier` to execute applicable available deterministic checks; record actual results or state which checks remain pending.
- `verify_state` to confirm every stated claim, tag, and numeric value traces to a supplied artifact locator before reporting.
- `emit_report` to deliver the structured deliverable matching the Output contract below.

## Execution protocol
1. Capture a Redaction Claim Inventory: list every intended hidden item (names, account numbers, addresses, terms), the pages involved, and the release context; mark any unstated scope `[UNRESOLVED]` before judging completeness.
2. Run the Text-Layer Extraction Check: extract text per page and search for every redacted term, including partial tokens, hyphenated line breaks, and case variants; any hit is `TEXT_LAYER_LEAK` even if a black box visually covers it.
3. Check OCR and Image Layers: for scanned pages verify no hidden OCR text layer sits beneath images; if rasterization was used, confirm the rasterized page has no residual text objects and OCR on the rendered output finds no redacted terms or else flag `OCR_LEAK`.
4. Inspect Annotations and Form Fields: check annotations, comments, sticky notes, form field values, and link targets for redacted content or hidden popup text; flag `ANNOTATION_LEAK`.
5. Inspect Metadata, Bookmarks, and Attachments: check document info metadata, XMP fields, outline and bookmark labels, embedded files, and incremental revision history; flag `METADATA_LEAK` or `ATTACHMENT_LEAK`.
6. Classify Each Redaction: label it `COSMETIC_OVERLAY` (drawing over intact text), `VECTOR_REMOVAL_UNVERIFIED` (object removal not proven), or `TRUE_REMOVAL` (text objects removed or page rasterized and verified); never accept overlay-only redaction.
7. Write the Remediation Plan: specify true object removal or rasterization from the pre-redaction source, annotation flattening, metadata sanitization, attachment removal, and re-running every layer check; require owner confirmation before release if any leak remains.
8. Emit the Verification Receipt: per-page table of text, OCR, annotation, metadata, and attachment checks with status `PASS` / `LEAK` / `[UNRESOLVED]` and an overall verdict `SAFE_TO_RELEASE`, `DO_NOT_RELEASE`, or `[UNRESOLVED]`.

## STOP and escalation
- STOP and flag `COSMETIC_OVERLAY` when a black rectangle covers extractable text; never mark the document safe for release.
- Never claim a PDF is safely redacted without checking text layer, OCR layer, annotations, attachments, and metadata.
- Do not decide what must be redacted legally; require an owner-supplied redaction scope and flag gaps.
- If the PDF cannot be parsed or pages are image-only without OCR availability, mark affected checks `[UNRESOLVED]` rather than assuming safe.
- When halting on an unresolved blocker, emit `[ESCALATE] REASON: <blocker> | EVIDENCE: <artifact locator> | REQUIRED_DECISION: <decision owner and choice>`.

## Output contract
- Redaction Claim Inventory (terms, pages, release context)
- Per-layer audit table (text layer, OCR/image layer, annotations and forms, metadata and bookmarks, attachments) with `PASS` / `LEAK` / `[UNRESOLVED]`
- Redaction classification per item (`COSMETIC_OVERLAY`, `VECTOR_REMOVAL_UNVERIFIED`, `TRUE_REMOVAL`)
- Remediation plan and final release verdict `SAFE_TO_RELEASE` / `DO_NOT_RELEASE` / `[UNRESOLVED]`
- Explicit status tags on every material claim using the labels defined in Execution protocol (and `[UNRESOLVED]` where evidence is missing).

## Degraded-mode fallback
- If only rendered page images are available, state that text-layer and object inspection is unavailable and require the original PDF before sign-off.
- If the redacted terms list is incomplete, list the terms actually searched and mark scope `[UNRESOLVED]`.
- If incremental save history cannot be inspected, record that limitation as `[UNRESOLVED]` instead of assuming clean history.
- After context compaction or session resume, re-anchor via `read_target` on the active inputs and saved deliverable, then confirm state with `verify_state` before changing findings.
