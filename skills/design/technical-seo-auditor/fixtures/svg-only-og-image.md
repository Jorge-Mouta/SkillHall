# Seeded Defect: SVG-Only OpenGraph Preview Image

A static catalog page declares `<meta property="og:image" content="https://example.org/assets/card.svg">`
with no `og:image:width`, no `og:image:height`, no `og:image:alt`, and no
`twitter:card` (`summary_large_image`) tag. Major social crawlers ignore SVG
preview images and fail to render a rich share card.
