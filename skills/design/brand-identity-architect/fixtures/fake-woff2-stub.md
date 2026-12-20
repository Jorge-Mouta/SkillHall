# Seeded Defect: Fake .woff2 Font Stub

Typography setup references `fonts/BrandSans.woff2` with `font-display: swap`,
but creates a 0-byte empty file (or 32-byte dummy stub) in `site/fonts/` to
satisfy path checks instead of providing a real self-hosted `.woff2` binary.
