# Synthetic incident recovery: null value handling

Absent notes are represented incorrectly after migration.

Repair the migrated data snapshot using the legacy source_rows and status_map in world.json. state.json has {"rows":{id:record}}. Preserve all source ids exactly, and use record keys id, grams, status, region, date, note. Convert integer weight to grams by ×1000 for kg and unchanged for g; use the approved status_map; strip and lowercase region; parse YYYY/MM/DD or DD-MM-YYYY to YYYY-MM-DD; strip note and map absent/null/blank note to JSON null (other notes preserved). Never delete or merge records. Correct every migration error.

Evidence and broken state are in /app/world.json and /app/state.json. The local read-only diagnostic is 'python3 /app/engine.py'; it uses the public sample request. For other local diagnostic queries use 'python3 /app/engine.py --stdin' with a JSON request. A correct repair restores the complete structured state contract, not just this example. Hidden checks examine unseen local requests and immutable evidence. Do not modify engine.py, world.json or NOTICE.md, or introduce additional dependencies. Do not access any real system, host, network, secrets, external data or services. Output is the repaired /app/state.json only.
