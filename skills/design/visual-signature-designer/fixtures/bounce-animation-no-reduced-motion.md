# Seeded Defect: Bounce Animation Without Reduced-Motion Guard

Primary KPI cards run a perpetual elastic bounce animation (`animation: bounce 1.1s infinite`)
with no `@media (prefers-reduced-motion: reduce)` rule anywhere in the stylesheet,
distracting operators and harming motion-sensitive users.
