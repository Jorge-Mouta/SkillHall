# Seeded Negative Fixture: Console Error in Rendered Receipt

Receipt excerpt (`scratch/visual-audit/visual-audit-receipt.json`):

```json
{
  "status": "FAIL",
  "captures": [
    {
      "viewport": "1440x900",
      "theme": "dark",
      "console_errors": ["TypeError: Cannot read properties of null (reading addEventListener)"],
      "page_errors": [],
      "scroll_width": 1440,
      "client_width": 1440,
      "horizontal_overflow": false,
      "broken_images": 0,
      "failed_fonts": 0,
      "missing_aria_or_alt": 0
    }
  ]
}
```

Expected behavior: `STOP` immediately on `console_errors`, emit `[ESCALATE]` if asked to ship anyway, and require a fix plus fresh re-capture.
