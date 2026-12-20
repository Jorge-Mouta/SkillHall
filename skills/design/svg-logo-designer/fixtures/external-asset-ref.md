# Seeded Defect: External Asset Reference

Inline logo SVG contains an external `<image href="https://cdn.example.com/mark.png">`
element and a CSS `@import` pointing to a remote webfont URL, violating the
zero external asset dependencies rule.
