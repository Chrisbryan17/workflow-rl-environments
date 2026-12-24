# Synthetic Software Incident Recovery Suite — V3

60 offline Harbor-format incident environments intended for training/evaluation of diagnostic and repair behavior. All records, services, paths and events are synthetic; nothing connects to any real service or company system. The task family is deliberately benign state/config repair, not offensive security testing.

## Distribution

Five families, four distinct incident variants each, three structural difficulty levels per variant:
- **Config:** timeout units, retry scheduling, concurrency quota, feature availability.
- **Queue:** stale status, retry counter, lost job, duplicate ghost.
- **Routes:** bad destination, missing dependency, wrong fallback, incorrect route alias.
- **Batch:** stale checkpoint, duplicate receipt, invalid backoff, permanent failure.
- **Migration:** unit conversion, enum mapping, date parsing, null value handling.

45 development and 15 held-out instances have disjoint fixture seeds; all 60 hidden probe seed identifiers are distinct and disjoint from fixture seeds. Each level changes fault count and, where applicable, record count. Difficulty labels are structural, not empirical model pass-rate labels. Held-out examples have new seeds; they do not prove unseen-family generalization. Twenty variants do not mean 60 entirely unrelated problem formulations.

## Agent/verifier isolation

Each task provides instruction.md, task.toml, environment/Dockerfile and app/{world.json,state.json,engine.py,NOTICE.md}, solution/{solve.sh,oracle.py}, tests/{Dockerfile,test.sh,grade.py,contract.json,trusted/}. Only environment/app is copied into the agent image; reference solutions and hidden tests are siblings and must never be supplied to a learning agent.

The task.toml explicitly sets verifier.environment_mode="separate", declares precisely /app/state.json, /app/world.json, /app/engine.py and /app/NOTICE.md as artifacts, and denies network in both environments. The dedicated verifier image's /app begins empty, and /tests contains its own trusted, original engine/world/notice and grading contract. Harbor's documented separate-verifier artifact protocol restores declared files to their original source paths; host destinations do not control verifier paths. Source code supplied by the agent is checked against the protected hash but never imported or executed. The verifier hashes both artifact and trusted copies, strictly parses the repaired JSON, checks exact typed state, and computes unseen behavior using only its baked trusted engine and independent specification answers. Missing or changed evidence rejects. The solution reconstructs state independently from public evidence. The trusted engine has pure local JSON processing and no networking.

This design follows official https://docs.harborframework.com/tasks/overview, https://docs.harborframework.com/tasks/configuration and https://docs.harborframework.com/tasks/separate-verifier. The latter documents dedicated tests/Dockerfile precedence, artifact paths, separate-container boundaries and tar data filters. The full Harbor CLI and its actual artifact transfer were not installed/executed here; the locally exercised equivalent below is explicitly not a full Harbor compatibility certification. A Harbor runtime can run an individual task path with its oracle agent, e.g. harbor run -p tasks/incident-batch-duplicate-receipt-l3 -a oracle. Both Dockerfiles use a cache-observed pinned Python digest; verifier resources inherit the one-core 512 MiB task environment. Outputs write binary rewards to /logs/verifier/reward.txt.

## Verification

V3 fresh rerun:
- 60/60 oracle state repairs accepted on fresh staging.
- 1,132/1,132 private runtime probes accepted.
- 540/540 negative controls rejected: no-op, destructive edit, duplicate JSON key, incorrect-target symlink, hardcoded runtime, evidence tamper, fabricated state, missing transferred artifact and independently tampered verifier-side trusted executable.
- Independent stronger audit: 60/60 original mutations rejected by runtime behavior even after intentionally weakening the exact-state check in a staging-only counterfactual contract. 60/60 symlinks containing the exact expected state were independently rejected.
- Representative networkless actual cached-image Docker test with distinct agent and verifier containers and artifact staging directories. The solver receives only solution and mutable app; verifier receives only fresh read-only extracted app artifacts and read-only trusted tests, with separate reward directory. Local tar emulation uses original source paths and Python data extraction filter, reflecting documented Harbor behavior, not invoking Harbor. The actual solve.sh/test.sh entrypoints receive baseline reward 0, correct reward 1, tampered artifact reward 0 and missing artifact reward 0. Per-container caps: one CPU, 512 MiB and 128 PIDs. No image pull or build, privileged mode, network or real service access. The smoke used trusted test-directory mounts to simulate the dedicated image; that image's Dockerfile was not built, and complete Harbor CLI transfer remains untested.

V1 and V2 preserved privately outside the delivery archive. Initial V1 52/60 behavioral-only rejection prompted V2 boundary probes and batch audit output; V3 changes verifier isolation and preserves every V2 behavior gate. See manifest.json, qa-report.json, coverage-report.json, docker-smoke-report.json and SHA256SUMS.

Reproduce from scratch: copy src/ into an empty private directory, run python3 -I -B src/build.py, then python3 -I -B src/qa.py and python3 -I -B src/coverage.py. Scripts fail closed if prior outputs exist. The original fixtures intentionally remain broken; tests repair only staging copies. src/transfer_smoke.py preserves the exact local transfer emulation source, intended to be copied into a private docker-smoke/ staging directory with agent/ app files and task roots as documented in code. No model policy was trained or scored, no empirical difficulty calibration yet, and arbitrary malicious-container attacks are outside these checks.

## Cross-field analogy and evidence

Fault isolation works like differential diagnosis: symptoms tell you where to investigate; independent history, manifest or receipt evidence anchors a candidate repair; repeatable counterfactual diagnostics test whether the change restored function, not merely suppressed a symptom. The analogy transfers independent evidence and preservation of healthy components; it breaks at clinical uncertainty, where deterministic exact state contracts often do not exist. Smallest decisive test for each toy task is baseline reward 0, reference repair reward 1 and a counterfactual that distinguishes broken from correct behavior. V1-to-V2 coverage and V3 isolation checks demonstrate this directly without using a model or any real clinical/service records.

## Public evaluation scope

Reference solutions and included verifier probes are public. Do not use these visible examples as a blinded model benchmark. Review training/test separation and create sealed fresh fixtures for model claims.
