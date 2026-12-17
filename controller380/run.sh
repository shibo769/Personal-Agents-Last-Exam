#!/bin/bash
set -euo pipefail
package=lifepacks/scoped-manuscript-revision
root="$GITHUB_WORKSPACE/control/controller380"
tasks="$RUNNER_TEMP/tasks"
ev="$RUNNER_TEMP/evidence"
export PYTHONPATH="$root:$PWD/$package/authoring/responses:$PWD/$package/authoring"
export PYTHONUNBUFFERED=1
export PYTHONDONTWRITEBYTECODE=1
if [[ "$1" == preflight ]]; then
  test -z "${OPENAI_API_KEY:-}"
  bash "$package/authoring/codex/compile.sh" "$tasks"
  for arm in unhinted hinted; do
    image="pale-pair380:$arm"
    docker build --quiet -t "$image" "$tasks/$arm/environment"
    docker image inspect --format '{{.Id}}' "$image" > "$ev/$arm.id"
    sed -i "/^\[environment\]$/a docker_image = \"$image\"" "$tasks/$arm/task.toml"
    grep -F "docker_image = \"$image\"" "$tasks/$arm/task.toml"
  done
  (cd "$tasks" && find . -type f -print0 | sort -z | xargs -0 sha256sum) > "$ev/input.sha256"
  python -c 'import meter,judge; assert meter.price(dict(input_tokens=2,output_tokens=1,total_tokens=3,input_tokens_details=dict(cached_tokens=1)))==484'
  for mode in hinted; do
    arm=unhinted
    if [[ "$mode" == hinted ]]; then arm=hinted; fi
    harbor run --yes --no-force-build --max-retries 0 -p "$tasks/$arm"       -a offline:OfflineResponses -m openai/gpt-6.2-astra --ak mode="$mode"       --jobs-dir "$ev/offline" --job-name "$mode" || test "$mode" == missing
  done
  python - "$ev/offline" > "$ev/checks.json" <<'PY'
import json,sys
from pathlib import Path
from check_offline import check_job
print(json.dumps(dict(model_rollouts=0,controls=dict(hinted=check_job(Path(sys.argv[1]),"hinted")))))
PY
  echo 'Repeated hinted three-session control verified'
  exit 0
fi
test "$1" == execute
: "${OPENAI_API_KEY:?Personal credential required}"
test -s "$ev/checks.json"
for arm in hinted; do
  trial="$arm-1"
  test ! -e "$ev/jobs/$trial"
  (cd "$tasks" && sha256sum --quiet -c "$ev/input.sha256")
  test "$(docker image inspect --format '{{.Id}}' "pale-pair380:$arm")" = "$(cat "$ev/$arm.id")"
  export TRIAL_LEDGER="$ev/$trial.usage.jsonl"
  test ! -e "$TRIAL_LEDGER"
  echo "Starting $trial"
  harbor run --yes --no-force-build --max-retries 0 -p "$tasks/$arm"     -a meter:MeteredResponses -m openai/gpt-6.2-astra     --jobs-dir "$ev/jobs" --job-name "$trial" || echo "Check for pending verifier on $trial"
  python "$root/judge.py" "$ev/jobs/$trial" "$ev/$trial.judge" "$tasks/$arm"
  python - "$ev/$trial.judge/summary.json" "$TRIAL_LEDGER" <<'PY'
import json,sys
from pathlib import Path
data=json.loads(Path(sys.argv[1]).read_bytes())
cost=sum(json.loads(l)["usd_times_10m"] for l in Path(sys.argv[2]).read_text().splitlines())/1e7
print("Score", data["total"], "pass", data["full_pass"], "agent estimated cost USD", cost)
if cost>11: raise SystemExit("Unexpected overspend. Pause before new trial.")
PY
done
