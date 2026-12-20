# Seeded Defect: Unpinned CDN Dependency and UTF-8 BOM

`index.html` loads an external CDN script using `@latest` with no subresource
integrity hash, uses root-absolute `/assets/app.js`, and `manifest.json` starts
with a UTF-8 BOM (`EF BB BF`).
