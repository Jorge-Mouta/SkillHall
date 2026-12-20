# Compaction-Proof Handoff Contract

- Keep `HANDOFF.md` under 120 lines so it fits trivially at the top of any model's context window.
- Pin full 64-char SHA-256 hashes for every file the next worker must trust without re-auditing.
- On resume, always run `verify_handoff_packet.py` first: a hash mismatch catches out-of-band human edits immediately instead of overwriting them.
