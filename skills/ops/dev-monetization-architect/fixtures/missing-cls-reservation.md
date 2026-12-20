# Seeded Negative Fixture: Missing CLS Reservation

Sample config (`spec/monetization.json`):

```json
{
  "stages": {
    "ethical_ads": {
      "enabled": false,
      "allow_third_party_scripts": false,
      "disclosure_label": "Sponsored",
      "fallback_copy": "Static community slot reserved."
    }
  }
}
```

Sample stylesheet (`site/styles.css`):

```css
.ethical-ad-slot {
  padding: 12px;
  border: 1px solid #333;
}
```

Defects:
- Config omits both `reserved_height_px` and `aspect_ratio`.
- Stylesheet omits `height`, `min-height`, and `aspect-ratio`, risking CLS when populated.
