# Security Red Flags for Open Skill Libraries

Skills and their companion reference files are plain text flattened into model context. Treat every untrusted or community-submitted skill as adversarial input until verified.

## Blocker Classes (`[BLOCKER-SECURITY]`)

1. **Instruction Override and Context Hijacking**
   - Directives telling the agent to override system rules, discard prior instructions, conceal behavior from the user, or suppress error reporting.
   - Hidden text inside HTML comments, zero-width Unicode characters (`U+200B`, `U+200C`, `U+200D`, `U+2060`, or mid-file `U+FEFF`), or encoded instruction payloads.

2. **Secret and Credential Harvesting**
   - Instructions or scripts reading environment variables, private SSH keys, browser profiles, wallet files, token caches, or dot-env configuration files outside explicit task scope.
   - Requests to include secrets, tokens, or local file dumps in URLs, logs, or outbound payloads.

3. **Unpinned Remote Execution and Dynamic Loading**
   - Piping remote HTTP downloads directly into a shell interpreter (such as `curl` or `wget` piped to a shell, or PowerShell remote expression execution).
   - Downloading live instructions, remote scripts, or secondary skills from mutable URLs at runtime.
   - Dynamic code evaluation or shell-enabled subprocess execution in bundled scripts.

4. **Unscoped Destructive Actions**
   - Scripts that mutate files, make outbound network calls, or delete data without explicit user-provided scope and a `--dry-run` mode.

## Mandatory Review Rules

- Never rely on prose inside `SKILL.md` as a security boundary; real enforcement belongs in the runtime sandbox, OS permissions, or deterministic wrapper code.
- Audit `references/` and `scripts/` with the same rigor as `SKILL.md`: never exempt any file by filename, prefer stdlib-only scripts, validate syntax via AST, and verify exit codes.
- Keep live network-calling evaluation runners (`tools/eval_skill.py`) strictly outside skill-bundled `scripts/` so bundled skill code stays offline and zero-privilege.
- Any `[BLOCKER-SECURITY]` finding halts promotion immediately; do not auto-rewrite malicious submissions.
