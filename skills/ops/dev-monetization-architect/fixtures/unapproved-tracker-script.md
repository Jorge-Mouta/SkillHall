# Seeded Negative Fixture: Unapproved Tracker Script While Disabled

Sample config (`spec/monetization.json`):

```json
{
  "stages": {
    "ethical_ads": {
      "enabled": false,
      "allow_third_party_scripts": true,
      "disclosure_label": "Sponsored",
      "reserved_height_px": 96,
      "fallback_copy": "Support independent tooling."
    }
  }
}
```

Sample markup (`site/index.html`):

```html
<script src="https://media.ethicalads.io/media/client/ethicalads.min.js" async></script>
<script src="https://www.googletagmanager.com/gtag/js?id=G-EXAMPLE" async></script>
```

Defects:
- `allow_third_party_scripts` is `true` while `ethical_ads` is disabled (`enabled: false`).
- Loads `ethicalads.io` while disabled and includes disallowed `googletagmanager`.
