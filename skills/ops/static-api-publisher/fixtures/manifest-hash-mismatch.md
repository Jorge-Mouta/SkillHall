# Seeded Defect: Manifest Hash Mismatch and Unstable Timestamp

The integrity manifest records a stale SHA-256 digest for `api/v1/catalog.json`
because the generator embeds a wall-clock `generated_at` timestamp on every run
and hashes pre-serialized text rather than final emitted bytes.
