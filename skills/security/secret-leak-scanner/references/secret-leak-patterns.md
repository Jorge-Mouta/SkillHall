# Secret Leak Patterns Reference

## Table of Contents

- [Redaction Standard](#redaction-standard)
- [Provider Prefix Families](#provider-prefix-families)
- [Private Keys and Sensitive Filenames](#private-keys-and-sensitive-filenames)
- [Client-Bundle Service-Key Traps](#client-bundle-service-key-traps)
- [Hardcoded Assignments and Placeholders](#hardcoded-assignments-and-placeholders)
- [Shannon Entropy Thresholds](#shannon-entropy-thresholds)
- [Severity Classification](#severity-classification)

## Redaction Standard

Never echo raw secret values in reports, pull-request comments, tickets, or logs.

- Values longer than 8 characters: show first 4 characters, ellipsis, and last 2 characters (`first4...last2`).
- Values of 8 characters or fewer: replace every character with `*`.
- Documentation examples: always use explicit redacted placeholders such as `sk_live_<REDACTED>`, `ghp_<REDACTED>`, or `AKIA<REDACTED>`.

## Provider Prefix Families

Detect high-signal vendor token prefixes regardless of variable name:

| Family | Pattern Shape (Conceptual) | Severity | Notes |
| :--- | :--- | :--- | :--- |
| Payment secret keys | `sk_live_...`, `sk_test_...`, `rk_live_...` followed by >=16 base62 chars | `CRITICAL` | Test keys can still expose sandbox billing/customer state. |
| Cloud access key IDs | `AKIA` or `ASIA` followed by 16 uppercase alphanumeric chars | `CRITICAL` | Check adjacent lines for paired secret access key. |
| Code-host tokens | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, or `github_pat_` tokens | `CRITICAL` | Treat fine-grained and classic PATs identically for revocation. |
| Model / API keys | `sk-proj-...`, `sk-ant-...` followed by >=20 token chars | `CRITICAL` | Common in AI-generated scripts and notebook commits. |
| Messaging bot tokens | `xoxb-`, `xoxp-`, `xoxa-`, `xoxs-` tokens | `CRITICAL` | Can read channels or trigger workspace actions. |
| Browser/cloud API keys | `AIza` followed by 35 URL-safe token chars | `CRITICAL` | Even restricted keys should not carry broad service scopes. |
| Mail relay keys | `SG.` prefix with two dot-separated segments | `CRITICAL` | Enables spoofing and spam relay if leaked. |
| Signed JWT tokens | Three base64url segments beginning with `eyJ...` | `MODERATE` / `CRITICAL` | Escalate to `CRITICAL` if payload or nearby code marks `service_role` or long-lived admin claim. |

## Private Keys and Sensitive Filenames

Flag any file containing PEM private-key headers (`BEGIN PRIVATE KEY`, `BEGIN RSA PRIVATE KEY`, `BEGIN EC PRIVATE KEY`, `BEGIN OPENSSH PRIVATE KEY`, `BEGIN DSA PRIVATE KEY`).

Flag committed credential filenames (excluding explicit template/example variants):

- Local dotenv files (unless suffixed `.example`, `.sample`, `.template`, or `.dist`).
- SSH private-key files (RSA, ECDSA, or Ed25519 key files without `.pub`).
- Network and package-registry credential files (`.netrc`, `.npmrc` containing auth tokens).
- Cloud CLI credential stores inside repository trees.

## Client-Bundle Service-Key Traps

Frameworks statically inline variables carrying public prefixes into browser JavaScript bundles:

- `NEXT_PUBLIC_*`
- `VITE_*`
- `REACT_APP_*`
- `PUBLIC_*`
- `NUXT_PUBLIC_*`
- `EXPO_PUBLIC_*`

Any variable combining one of those prefixes with privileged suffixes (`SERVICE_ROLE`, `SERVICE_KEY`, `SECRET_KEY`, `PRIVATE_KEY`, `JWT_SECRET`, `ADMIN_TOKEN`, `DATABASE_URL`, `DB_PASSWORD`) is `CRITICAL` because end users can inspect the compiled bundle directly.

## Hardcoded Assignments and Placeholders

Inspect assignments matching credential-bearing keys: `password`, `passwd`, `secret`, `jwt_secret`, `api_key`, `apikey`, `access_token`, `auth_token`, `client_secret`, `private_key`, `webhook_secret`, `service_role_key`, `signing_key`.

Safe placeholder markers that suppress false positives when clearly synthetic:

- `<REDACTED>`, `REDACTED`, `EXAMPLE`, `PLACEHOLDER`, `YOUR_API_KEY`, `YOUR_SECRET`
- `changeme`, `replace_me`, `dummy`, `mock`, `sample`, `todo`, `fixture`
- Empty strings, single-word enum constants, or runtime lookup references (not literal values).

Do **not** treat a realistic-format token as safe solely because its filename contains `test`, `demo`, or `fixture`.

## Shannon Entropy Thresholds

Use Shannon entropy $H = -\sum p_i \log_2(p_i)$ as a secondary detector for unknown credential formats:

- Minimum candidate length: `24` characters (no whitespace).
- Default threshold: `4.5` bits/char (flag `MODERATE`).
- High-confidence threshold: `5.0` bits/char on mixed-class strings containing uppercase, lowercase, and digits/symbols.
- Common benign exclusions:
  - HTTP/HTTPS URLs and filesystem paths without embedded credentials.
  - Lockfile integrity hashes (`sha256-`, `sha512-`), git commit SHAs assigned to `commit`/`sha`/`digest`/`integrity`.
  - Standard RFC 4122 UUIDs.
  - Inline base64 data URIs (`data:image/...`).
  - Repeated or sequential character runs.

## Severity Classification

| Severity | Criteria | Gate Behavior |
| :--- | :--- | :--- |
| `CRITICAL` | Known provider secret, PEM private key, client-exposed service-role/secret key, committed dotenv/private-key file, hardcoded signing secret | Exit code `1` without `--dry-run`; block push/publish and rotate key |
| `MODERATE` | High-entropy unprefixed literal, standalone JWT literal, non-placeholder hardcoded password in config/code | Review context, redact/replace or document allowlist |
| `MINOR` | Suspicious value inside an example/template file or borderline entropy noise | Verify synthetic value and keep clean documentation |
