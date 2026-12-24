# Synthetic incident recovery: incorrect route alias

Legacy aliases erroneously replaced active registry paths.

Repair the endpoint routing table and service dependency graph using the approved endpoint_registry and service_catalog in world.json. state.json must be {"routes":{path:[primary,fallback_if_not_null]},"services":{service_id:sorted_required_service_ids}}. Preserve ordered primary-first failover; include every registered path and no legacy aliases. The local runtime checks graph health from input unavailable-service lists, including transitive dependencies. No real endpoint or networking is involved.

Evidence and broken state are in /app/world.json and /app/state.json. The local read-only diagnostic is 'python3 /app/engine.py'; it uses the public sample request. For other local diagnostic queries use 'python3 /app/engine.py --stdin' with a JSON request. A correct repair restores the complete structured state contract, not just this example. Hidden checks examine unseen local requests and immutable evidence. Do not modify engine.py, world.json or NOTICE.md, or introduce additional dependencies. Do not access any real system, host, network, secrets, external data or services. Output is the repaired /app/state.json only.
