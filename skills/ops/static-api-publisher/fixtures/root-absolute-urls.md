# Seeded Defect: Root-Absolute URLs

Generated `api/v1/index.json` emits `"href": "/api/v1/items/alpha.json"` and
`llms.txt` links to `"/downloads/alpha.zip"`, breaking when served under any
non-root subpath such as `/catalog/`.
