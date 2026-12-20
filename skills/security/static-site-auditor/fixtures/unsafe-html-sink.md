# Seeded Defect: Unsafe HTML Injection Sink

Client search rendering assigns untrusted catalog fields and query strings
directly into `innerHTML` and constructs `href` values without validating URL
schemes or escaping characters.
