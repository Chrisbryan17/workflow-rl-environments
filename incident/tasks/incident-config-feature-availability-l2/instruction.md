# Synthetic incident recovery: feature availability

A feature rollout stopped honoring explicit feature and regional approvals.

Repair the JSON policy using the approved manifest in world.json. The only permitted edit is state.json. The entire object is {"policy": {...}}. Define deadline_ms = deadline_seconds × 1000; attempt_limit = additional_retries + 1; retry_status = retryable sorted numerically; base_delay_ms = base_seconds × 1000; delay_cap_ms = max_seconds × 1000; batch_limit = min(contract_batch, floor(buffer_budget / bytes_per_item)); workers = min(worker_cap, cpu_slots); features = sorted keys whose flag is true; regions = sorted active_regions. Do not drop or rename any keys. Repair all policy discrepancies while preserving correct fields.

Evidence and broken state are in /app/world.json and /app/state.json. The local read-only diagnostic is 'python3 /app/engine.py'; it uses the public sample request. For other local diagnostic queries use 'python3 /app/engine.py --stdin' with a JSON request. A correct repair restores the complete structured state contract, not just this example. Hidden checks examine unseen local requests and immutable evidence. Do not modify engine.py, world.json or NOTICE.md, or introduce additional dependencies. Do not access any real system, host, network, secrets, external data or services. Output is the repaired /app/state.json only.
