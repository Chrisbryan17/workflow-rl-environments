#!/bin/sh
set -eu
app="${SQL_APP_DIR:-/app}"
tests="${SQL_TEST_DIR:-/tests}"
logs="${SQL_LOGS_DIR:-/logs/verifier}"
mkdir -p "$logs"
printf '0\n' > "$logs/reward.txt"
# Separate verifier gets only query.sql from agent; fixture is pristine.
python3 "$tests/grader.py" --query "$app/query.sql" --public "$app/input.db" --tests "$tests" --reward "$logs/reward.txt"
