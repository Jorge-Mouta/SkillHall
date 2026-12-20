# Seeded Defect: Invalid JSON-LD and Unescaped Script Close

A generated `<script type="application/ld+json">` `DataCatalog` block emits a
trailing comma that breaks strict JSON parsing and embeds an unescaped
`</script>` sequence inside a description field, risking script-tag breakout.
