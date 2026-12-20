# Seeded Defect: Theme Polarity Flash

Dark mode is applied only inside a post-mount client effect with no CSS
`color-scheme` declaration and no pre-paint polarity attribute on the root
document element, causing a visible flash that breaks zero-flash switching.
