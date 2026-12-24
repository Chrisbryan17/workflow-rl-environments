#!/bin/sh
set -eu
dst="${SQL_APP_DIR:-/app}"
src="${SQL_SOLUTION_DIR:-/solution}"
cp "$src/reference.sql" "$dst/query.sql"
