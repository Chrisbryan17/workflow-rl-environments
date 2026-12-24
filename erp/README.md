# Synthetic ERP reconciliation RL laboratory (evaluation v1)

A deterministic, self-contained suite of 60 task instances across five business-process families (12 each), not 60 separate process families. Each family has four independently seeded scenarios at each of three structural difficulty levels. Forty-five development seeds (100000-series) and fifteen held-out seeds (900000-series) are disjoint. Held-out fixtures are programmatically verified, not yet used to establish model generalization. The included verifier truths are now public; use distinct sealed fixtures for blind evaluation.

## What the agent sees
Only the task instruction, task configuration and environment folder with synthetic, shuffled world.json. The reference agent and hidden expected output are not copied into the agent image. The agent emits /app/result.json; no external API, real customer data, credential, payment, posting, or company project is used. The separate verifier receives world and result artifacts; it neither loads user-supplied Python nor executes generated code. It compares SHA-256-bound input and strict JSON data against independently constructed truth and writes a 0/1 reward.

## Families
- Three-way match: PO receipts, sequential invoice approval, supplier/price mismatch, over-billing and void/closed records.
- Payment reconciliation: partial or full allocation, overpayments, unmatched references, supplier/currency mismatch, settled balances and void remittances.
- Returns and credits: quantity authorizations, date windows, condition-dependent credits with exact integer arithmetic, historical partial and excess credits.
- Inventory ledger: atomic transfers, receipt/issue/writeoff, insufficient stock, physical counts and void movement isolation.
- Journal audit: balanced debit/credit tests, account policy, immutable source amounts, vendor mismatch, duplicate source and signed AP changes.

All monetary totals within a single task use its base currency. Payment tasks explicitly reject foreign-currency remittances; no conversion is assumed. Real-world business controls are simplified policy specifications, not financial, tax or regulatory advice.

## Cross-field analogy and decisive tests
Conservation of material from physics is an analogy for double-entry bookkeeping: every accepted inventory transfer moves quantity between bins without creating any; every payment moves a known amount from outstanding to settled. The transferable concept is explicit balance conservation and a list of permitted boundary events. The analogy breaks for count corrections, writeoffs and returns/credit policies: real workflows can add/remove quantities or values under explicit rules, and monetary values cannot be conserved across unlike currencies. Independent validation checks balance equations rather than only repeating the reference implementation. The smallest decisive test is an otherwise-correct answer with a one-unit or one-cent change; exact grading rejects all 60 such mutations. A correct answer submitted against altered records also fails.

## Reproduce and validate
Linux with Python 3.11+, from this component root:
- python3 -I master/generate.py "$PWD/repro" creates a new task tree without overwriting frozen tasks. Repro must be a new sibling of tasks.
- python3 -I master/validate.py invokes all 60 reference solve shell scripts and all verifier test shell scripts. It uses one available host CPU and up to 2 GiB address space, tests the independent construction vs reference implementation, and writes qa/local-validation.json.
- For Harbor: install a compatible version only in an authorized isolated workspace, then invoke its Oracle agent with a task folder. This suite uses schema 1.4, separate verifier Dockerfile and /app/world.json plus /app/result.json artifacts. Harbor was not installed or executed here; task structure and TOML parsed, host shell entrypoints and a two-container smoke did run. No remote training or paid calls.

Official Harbor reference: https://docs.harborframework.com/tasks/overview , https://docs.harborframework.com/tasks/separate-verifier , https://docs.harborframework.com/tasks/configuration .

The generator creates truth while constructing scenario events without importing the reference solver. The reference solver instead derives decisions from visible records. The verifier performs strict exact data comparison, not a second invocation of the solver. Further validation checks accounting/inventory conservation. Difficulty labels are structural, not calibrated against actual frontier models. Before sale: obtain buyer agreement, preference/failure distribution and task acceptance on an independent real agent panel; verify Harbor end-to-end with the buyer's runtime. No sale, payout eligibility, or listing has been established.

## Evidence
900 entrypoint evaluations: 120 reward 1 (oracle and restored), 780 reward 0 (13 controls per task). Controls: missing/no-op result, empty object, wrong numeric value, float/integer mismatch, boolean/integer mismatch, extra key, dropped row, duplicate JSON key, malformed JSON, altered input identity, cross-task replay, symbolic link, oversized result. The 2,699 decisions include approvals, partials, voids, duplicate sources, inventory shortages and other explicit exception classes. All 60 fixture hashes and identifier-independent decision-sequence signatures are unique. Per-family decision volumes rise by difficulty.

One held-out hard three-way task solved and separately graded in two capped local Docker containers using existing Python 3.11 slim-bookworm. Both network disabled, one CPU/512 MiB/128 PIDs, no-new-privileges, all Linux capabilities dropped, read-only root filesystem. Agent phase received only its staging artifacts and oracle files; grader phase received world/result and separate tests. Final reward 1. No Harbor CLI, Dockerfile image build or live model run occurred. No image pull.

