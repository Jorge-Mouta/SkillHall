# Quarantined skill drafts

These packages implement [proposal #2](https://github.com/pipeline-foundry/SkillHall/issues/2) and [proposal #3](https://github.com/pipeline-foundry/SkillHall/issues/3). They use the normal layout beneath `drafts/skills/` so the production catalog, which scans `skills/`, cannot publish them prematurely. The backlog entries remain planned. Both packages retain `DRAFT` and `[UNVALIDATED-DRAFT]` until their missing controlled baseline and empirical promotion evidence are available.

| Package | Proposed job | Scope distinction |
| --- | --- | --- |
| `writing/anti-slop-editor` | `writing.editorial_tightening` | Narrow filler deletions and an explicit claim-preservation check for editorial drafts. Broader analytical editing remains with `writing/technical-prose-editor`; UI and hero copy remain with the existing product copy skills. |
| `writing/claim-evidence-linker` | `audit.evidence` | Build a claim-to-source-anchor map and an evidence-gap worklist for reports and proposals. Existing manuscript citation auditing remains with `writing/claim-evidence-auditor`. |

Each package has eight positive, eight negative and four sibling trigger cases, partitioned into train and validation sets, plus a capability task, a regression task and two holdouts. The fixture oracles have deterministic assertions. These checks do not measure actual model performance or establish semantic equivalence or source credibility.

## Local verification

```sh
python scripts/lint_skill.py drafts/skills --all --format json
python drafts/verify_drafts.py
python scripts/build_catalog.py --dry-run
```

The checker fixture runner invokes the two owned read-only verifiers and tests valid input, negative cases, malformed JSON, exit codes, and preservation of the input bytes. It makes no network or model calls.

Latest local verification on the branch based on `4776923`:

| Check | Result |
| --- | --- |
| Draft skill lint | PASS, zero blockers or warnings (3.4 s) |
| Anti-slop checker fixtures | 10/10 passed |
| Claim-evidence checker fixtures | 13/13 passed |
| Static oracle assertions | 11/11 and 13/13 passed across four tasks each; empty-answer negative rejected for every task |
| Production catalog dry-run | PASS, 124 existing skills; both drafts excluded (1.17 s) |

The checker runner finished after the initial 10-second polling interval; exact elapsed time was not retained. No model evaluation, trigger precision/recall measurement, receipt generation, or promotion was performed. The distinct job boundaries remain subject to empirical review because both proposals have overlapping existing writing skills.

## Empirical promotion pending

Run the existing `tools/eval_skill.py` harness against each draft with real model and harness identifiers, authenticated endpoint configuration where needed, and `--k 3` or greater. For example, substituting the actual environment values:

```sh
python tools/eval_skill.py drafts/skills/writing/anti-slop-editor --harness <harness> --model <model> --model-tier frontier --endpoint <base-url> --k 3 --out-dir eval_runs/anti-slop-editor/<cell>
python tools/eval_skill.py drafts/skills/writing/claim-evidence-linker --harness <harness> --model <model> --model-tier frontier --endpoint <base-url> --k 3 --out-dir eval_runs/claim-evidence-linker/<cell>
```

Repeat using the required second harness and local or quantized model tier. Inspect the no-skill traces and compare discriminating task assertions, validation trigger metrics, repeatability and token ratio against `spec/promotion-receipt.schema.json` and the authoring promotion contract. Do not use mock results as empirical evidence. Resolve the proposed overlap boundaries using actual baseline and with-skill outputs before moving the drafts into `skills/writing/`, adding owning job metadata to `spec/curated.json`, updating the backlog and issuing any promotion receipt.
