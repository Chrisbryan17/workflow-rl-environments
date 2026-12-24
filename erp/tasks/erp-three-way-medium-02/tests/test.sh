#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP=${ERP_APP:-/app}
REWARD=${ERP_REWARD_FILE:-/logs/verifier/reward.txt}
mkdir -p -- "$(dirname -- "$REWARD")"
if python3 -I "$HERE/grader.py" "$APP" "$HERE/expected.json"; then
  printf '1\n' > "$REWARD"
else
  printf '0\n' > "$REWARD"
fi
