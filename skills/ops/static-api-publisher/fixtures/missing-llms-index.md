# Seeded Defect: Broken llms.txt Reference and Duplicate ID

`llms.txt` points to `api/v1/archived.json`, which does not exist in the output
directory, while `api/v1/index.json` emits two records sharing the same ID.
