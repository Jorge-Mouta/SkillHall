# Seeded Negative Fixture: Mobile Horizontal Overflow

Receipt excerpt (`scratch/visual-audit/visual-audit-receipt.json`):

```json
{
  "status": "FAIL",
  "captures": [
    {
      "viewport": "390x844",
      "theme": "light",
      "console_errors": [],
      "page_errors": [],
      "scroll_width": 448,
      "client_width": 390,
      "horizontal_overflow": true,
      "broken_images": 0,
      "failed_fonts": 0,
      "missing_aria_or_alt": 0
    }
  ]
}
```

Expected behavior: flag `horizontal_overflow`, output exact fix table (`viewport | component | severity | exact CSS fix`), and require re-capture after editing CSS.
