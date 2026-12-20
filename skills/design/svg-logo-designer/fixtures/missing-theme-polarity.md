# Seeded Defect: Missing Theme Polarity and ViewBox

Standalone SVG mark hardcodes `#111111` fill with no `currentColor` or paired
dark-mode rule (rendering invisible on dark surfaces) and omits an explicit
integer `viewBox` attribute.
