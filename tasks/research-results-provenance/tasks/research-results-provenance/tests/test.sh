#!/bin/bash
set -euo pipefail
tests_dir="$(cd "$(dirname "$0")" && pwd)"
log_dir="${PALE_LOG_DIR:-/logs/verifier}"
snapshot="${PALE_STATE_FILE:-/var/pale/collect/state.json}"
mkdir -p "$log_dir"
cp "$snapshot" "$log_dir/state.json"
exec node "$tests_dir/test_outcomes.cjs" "$log_dir/state.json" "$log_dir"
