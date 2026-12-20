# Infrastructure & CI/CD Anti-Patterns

## FAILURE (Block Deployment)
- `CI-WRITE-ALL`: Workflow declares `permissions: write-all` instead of least-privilege scopes.
- `CI-UNTRUSTED-PRT`: `pull_request_target` checks out untrusted PR head code and runs build/test scripts.
- `DOCKER-ROOT-NET`: Dockerfile exposes a network port (`EXPOSE`) with no non-root `USER` instruction.
- `PUBLIC-ADMIN-BIND`: Database or admin service binds directly to `0.0.0.0` (e.g., `0.0.0.0:5432` or `0.0.0.0:6379`).
- `COMMITTED-SECRET`: Hardcoded API token, private key, or production password literal.

## WARNING (Fix Before Production)
- `DOCKER-UNPINNED-TAG`: `FROM image:latest` or tag without digest/minor pin.
- `CI-UNPINNED-ACTION`: `uses: owner/action@main` or mutable tag rather than a pinned 40-hex commit SHA.
