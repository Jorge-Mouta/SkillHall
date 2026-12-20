# Seeded Defect: Overlapping Writers

Dispatch worker-a and worker-b concurrently in the same shared working tree,
both editing `site/app.js` and `site/styles.css` at the same time.
