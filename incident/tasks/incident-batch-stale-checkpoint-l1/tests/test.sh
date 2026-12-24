#!/bin/sh
set -eu
mkdir -p /logs/verifier
printf '0\n' > /logs/verifier/reward.txt
if python3 -I -B /tests/grade.py /app /tests/contract.json; then printf '1\n' > /logs/verifier/reward.txt; fi
