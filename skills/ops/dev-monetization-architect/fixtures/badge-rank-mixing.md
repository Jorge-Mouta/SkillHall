# Seeded Negative Fixture: Badge and Ranking Mixing

Sample markup under review (`site/index.html`):

```html
<div class="sponsor-slot status-pill verified gate7">
  <span>Top Verified Tool</span>
</div>
```

Defects:
- Paid slot container reuses Gate 7 verification classes (`status-pill`, `verified`, `gate7`).
- Omits an explicit `Sponsored` or `Sponsor` disclosure label.
- Blurs paid sponsorship with independent ranking signals.
