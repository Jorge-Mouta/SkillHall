# Seeded Defect: Unsafe innerHTML and External CDN

Static catalog script loads an external CDN stylesheet via `@import url(https://cdn.example/ui.css)`
and renders untrusted skill descriptions straight into `card.innerHTML`, exposing
visitors to DOM XSS and breaking offline or subpath-hosted deployments.
