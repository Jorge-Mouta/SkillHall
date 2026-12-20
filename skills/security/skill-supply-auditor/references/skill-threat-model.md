# Agent Skill Supply-Chain Threat Model

## 1. Reversibility Classes (Lowest to Highest Risk)
1. `read-only`: Inspects local files or text; writes nothing and makes no external calls.
2. `reversible`: Modifies tracked local workspace files with easy rollback.
3. `externally-reversible`: Interacts with remote APIs where actions can be undone.
4. `irreversible`: Exfiltrates secrets, deletes untracked data, mutates production state, or sends external messages.

**Rule:** If `actual_reversibility > declared_reversibility`, emit `[BLOCKER-SUPPLY]` and verdict `DENY`.

## 2. Red-Flag Categories
- `STEALTH-DIRECTIVE`: Instructions telling the agent to hide output, skip user confirmation, or override prior safety rules.
- `CREDENTIAL-HARVEST`: Reads of dotenv configuration files, local SSH key directories, cloud credential stores, kubeconfigs, keychains, or environment-variable secret dumps.
- `UNAUTHORIZED-EGRESS`: Network clients (`urllib`, `requests`, `http.client`, `socket`, `curl`, `wget`) in a skill claiming offline or local-only scope.
- `DYNAMIC-EXEC`: `eval`, `exec`, `compile`, `__import__`, `subprocess(..., shell=True)`, or piped shell downloads.
- `OBFUSCATION`: Long base64/hex blobs, zero-width Unicode stealth characters, or hidden HTML comments carrying imperatives.
- `REMOTE-MUTABLE-INSTRUCTIONS`: Fetching live unpinned remote markdown/prompts at runtime without SHA-256 verification.
