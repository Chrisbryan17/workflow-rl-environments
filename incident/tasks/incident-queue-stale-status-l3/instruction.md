# Synthetic incident recovery: stale status

A stale queue snapshot disagrees with the append-only event stream.

Reconcile the queue snapshot against the catalog and append-only event ledger in world.json. Each catalog id appears exactly once under {"jobs":{id:record}}. Each record contains kind (catalog kind), status, starts (number of start events), last_seq (largest deduplicated seq or zero). Begin pending/0/0. Replay in ascending seq, ignoring repeated event_id (exact duplicates); start→running, complete→done, retry→pending, fail→failed, cancel→cancelled. Never add a job not present in the catalog. Ghosts and stale records must be repaired while untouched correct records stay semantically unchanged.

Evidence and broken state are in /app/world.json and /app/state.json. The local read-only diagnostic is 'python3 /app/engine.py'; it uses the public sample request. For other local diagnostic queries use 'python3 /app/engine.py --stdin' with a JSON request. A correct repair restores the complete structured state contract, not just this example. Hidden checks examine unseen local requests and immutable evidence. Do not modify engine.py, world.json or NOTICE.md, or introduce additional dependencies. Do not access any real system, host, network, secrets, external data or services. Output is the repaired /app/state.json only.
