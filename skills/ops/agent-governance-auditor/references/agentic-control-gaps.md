# Four Agentic AI Control Gaps

1. **Logic Documentation Gap:** Prompts and model parameters encode decision logic outside traditional code; both must be version-pinned and change-controlled.
2. **Determinism & Variance Gap:** Single-sample testing cannot certify stochastic agents; require baseline evals, multi-run reliability (`pass^k`), and drift alerts.
3. **Combined Action-Scope Gap:** Audit the *composition* of tools an agent can chain (read sensitive data + mutate records + external egress), requiring least-privilege identity, `max_iterations`, human-in-the-loop checkpoints, and a kill switch.
4. **Vendor Model Change Gap:** Upstream provider updates mutate behavior silently unless model IDs are pinned to dated snapshots and re-tested on upgrade.
