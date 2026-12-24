# Synthetic SQL Analyst RL Task Pack — v1
## Contents and scope
This is an offline, entirely synthetic business-analytics taskset. It includes 60 tasks, 6 task families (10 each), three semantic difficulty levels (24 easy, 18 medium, 18 hard), 60 public working SQLite fixtures and 180 verifier-only holdouts. Each exercise requires a data-driven query that returns an exact ordered row/column contract on four independent fixture databases. No model outputs, human/customer records, employer data, purchased content, external services, or credentials were used.

| Family | Workflows |
|---|---|
| Orders | latest version/tie-breaking, customer joins, avoiding duplicate payment amplification, uncollected balance exceptions |
| As-of | price history, interval boundary and revision tie-breaking, unpriced records, historical-to-current repricing |
| Reconciliation | invoices, signed bank posting offsets, under/over payments, duplicate event revisions, unmatched references |
| Weighted | volume-weighted cost, weighted acceptance in integer basis points, per-region vendor ranking |
| Hierarchy | recursive cost-center rollups, direct-child and all-descendant reporting, budget variance |
| Cohort | first-event dates, observation-window censoring, same-day duplicate events, weekly retention, refunds and net revenue |

These are coding/analyst environments, not trained models or sequential long-running API replicas. Difficulty levels denote distinct logical demands; agent pass rates have not been empirically calibrated.

## Harbor packaging contract
Each folder under tasks-v1 has instruction.md, task.toml, environment/Dockerfile, environment/input.db, environment/schema.sql, solution/solve.sh + reference.sql, tests/test.sh + private fixtures + independent grader/oracle. task.toml follows Harbor schema_version 1.4 and uses separate verifier mode with the single /app/query.sql artifact. The verifier gets a fresh pristine public fixture; its private holdouts are only in tests/. Do **not** put the task root, solution, tests, manifest or seeds in an agent image or reveal them to a model. The Dockerfile's build context is the environment directory.

Official references: https://docs.harborframework.com/tasks/configuration and https://docs.harborframework.com/tasks/verifier. No Harbor CLI was installed or invoked on the VPS. The task config parses as TOML and layout matches documented shape; exact Harbor runner compatibility is pending an actual installed runner trial. Direct Docker smoke uses local cached python:3.11-slim-bookworm with the exact Dockerfile payload mounted at /app, not a built task image or Harbor run. Runtime network is disabled; future model-backed use may require appropriately governed agent-controller connectivity outside this task enclave.

## Grading, lineage and defense in depth
The accounting analogy is a controlled reconciliation ledger. The public database is the source ledger, the query is a transformation that must conserve the defined accounting quantities, and the separately computed Python ledger is the control account. What transfers: deterministic identities, provenance, uniqueness of source rows, and explicit reconciliation of exceptions; what does not: social judgment, ambiguous reporting preferences, and dynamic real-world ambiguity. The smallest decisive test is a reference query on public and heldout data versus the independent Python oracle, followed by a public-only literal solution that is actually correct on the public database but fails on hidden fixtures.

- The oracle implements business rules in Python row traversal, distinct from reference SQL; the grader requires exact column names, ordered rows, values and types. No floating-point tolerance is used.
- Every fixture is SHA-256 bound. The verifier executes a single statement against immutable read-only SQLite, with query_only and SQL action/function allowlisting, SQL length and VM step limits, row count limits, and fail-closed reward output.
- Three disjoint holdout seeds per task. Public memorized SQL literals were proven to match public expected rows and rejected by private holdouts. Included holdout fixtures and seeds are public; keep them outside agent runtime.
- Separate verifier configuration and the exact query-only artifact reduce the risk of agent-side grader tampering; not a general security proof against hostile sandbox escape or unknown Harbor implementation behavior. No arbitrary agent Python is run.
- Exact source and expected rows are included for evaluation. The manifest includes verifier seeds; do not make it available inside an agent runtime.

## Verified results (Dec 23/24 2026)
- 240/240 reference SQL vs independent Python oracle comparisons on generation.
- 60/60 actual solution.sh + test.sh host positives. Each task rejected 10 generic adversarial paths: absent output, wrong columns, empty output with correct schema, literal public hardcode, write mutation, multiple statements, attach database, PRAGMA, wrong sort, fixture tamper. 600/600 negatives plus 3 bounded resource-rejection tests. Host QA 30.367s, peak Python RSS 43,584 KiB. Stdlib only; host Python 3.14.4.
- 60/60 plausible primary business-rule mutants rejected (240/240 individual panels differ). Another 38/38 targeted semantic mutants (revision ties, rank direction, draft status, repeated same-day purchase) rejected (139/152 panels differ). All mutants execute valid SQL with correct output aliases.
- Deterministic second complete build was byte-for-byte identical including all 240 databases and manifest.
- One hard cohort task tested through isolated Docker solver and fresh verifier containers: positive reward=1, invalid query reward=0. Cached local Python 3.11.17, 1 CPU, 512 MiB memory, 128 process limit, no network, readonly root and all capacities dropped. Agent solver container had no tests/holdouts; verifier received only copied query.sql with pristine public DB. No new packages or images pulled.
- Reference solves and tests are independently implemented but were authored in the same work session; external independent human/model review and buyer acceptance remain outstanding. No claim of actual model competence, empirical pass-rate calibration, or market acceptance.

## Rerun privately
Generate a fresh reproducibility directory within this private root (never overwrite an existing one):

    PYTHONDONTWRITEBYTECODE=1 python3 generate.py --out "$PWD/tasks-reproduction"
    diff -qr tasks-v1 tasks-reproduction

To rerun the aggregate QA from a fresh private extracted copy of this pack, preserve the old receipt in that copy first (the scripts refuse to overwrite evidence):

    mv qa-receipt.json qa-receipt.original.json
    mv semantic-receipt.json semantic-receipt.original.json
    PYTHONDONTWRITEBYTECODE=1 python3 qa.py
    PYTHONDONTWRITEBYTECODE=1 python3 semantic_qa.py

One task's host entrypoints (in a fresh disposable directory within the private root, not an actual agent sandbox):

    mkdir -m 700 qa-example qa-example/logs
    cp tasks-v1/sql-cohort-10/environment/input.db qa-example/
    SQL_APP_DIR="$PWD/qa-example" SQL_SOLUTION_DIR="$PWD/tasks-v1/sql-cohort-10/solution" sh tasks-v1/sql-cohort-10/solution/solve.sh
    SQL_APP_DIR="$PWD/qa-example" SQL_TEST_DIR="$PWD/tasks-v1/sql-cohort-10/tests" SQL_LOGS_DIR="$PWD/qa-example/logs" sh tasks-v1/sql-cohort-10/tests/test.sh
    cat qa-example/logs/reward.txt

Run only in an isolated environment; license scope is defined in the root LICENSE and NOTICE.md.

## Checksums
Task manifest: de5adeead14e79f35858b675a02441b467a1bebf7b781c3c1883c657b98dce46
Host QA: 1eb46774d20f06bee6c274a381b23f4898a9bed2b6edd51861a33ff56559eb45
Semantic QA: 66d0fe3885cff9028148f6c67b517c6736a5fd5b1fbe2e6e517b808556f1bf06
Reproducibility: 0b4459bfd0e7392c0f140ca0dd3b3ab2eb1554a7083e71725bebf6cae25735a5
Docker smoke: 929552d5218b275e57a08a647e9be233b81a1103306d4a7c20de6289b1e371ba

