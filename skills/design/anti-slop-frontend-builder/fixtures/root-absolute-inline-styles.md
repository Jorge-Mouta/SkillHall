# Seeded Defect: Root-Absolute URLs and Inline Style Sprawl

Page template fetches `"/catalog.json"` and links `"/archives/sample.zip"` with
root-absolute URLs that break under subpath hosting, duplicates raw `#3b82f6` hex
values outside `:root`, and scatters `style="color: #fff; margin: 12px"` across
HTML elements instead of using token-bound classes.
