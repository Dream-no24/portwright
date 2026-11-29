#!/usr/bin/env bash
# Run exactly what action.yml's "Port and build for QNX 8.0" step runs, on this machine (Codespace, self-hosted box, laptop).
# Usage: bash scripts/action-local.sh <checkout-dir> "<cmake args>" [out-dir]
set -o pipefail
SRC="$(cd "$1" && pwd)"; CARGS="${2:-}"; OUT="${3:-$PWD/action-local-out}"; ACTION="$(cd "$(dirname "$0")/.." && pwd)"
export GITHUB_WORKSPACE="$SRC" GITHUB_REPOSITORY="local/$(basename "$SRC")" RUNNER_TEMP="$(mktemp -d)"
export GITHUB_OUTPUT="$RUNNER_TEMP/out.txt" GITHUB_STEP_SUMMARY="$RUNNER_TEMP/summary.md"
# the step body, copied from action.yml (inputs substituted)
python3 - "$ACTION/action.yml" > "$RUNNER_TEMP/step.sh" <<'PY'
import sys, re
y = open(sys.argv[1]).read()
body = y.split("- name: Port and build for QNX 8.0", 1)[1].split("run: |", 1)[1].split("\n    - name:", 1)[0]
print("\n".join(l[8:] for l in body.splitlines()))
PY
sed -i "s|\${{ github.action_path }}|$ACTION|g; s|\${{ inputs.cmake-args }}|$CARGS|g; s|\${{ inputs.max-iterations }}|6|g" "$RUNNER_TEMP/step.sh"
# same as the action's "Install portwright" step, but in a throwaway virtualenv
python3 -m venv "$RUNNER_TEMP/venv" && "$RUNNER_TEMP/venv/bin/pip" install -q "$ACTION" && export PATH="$RUNNER_TEMP/venv/bin:$PATH"
export PW_SDP="${QNX_SDP_ROOT:-$HOME/qnx800}"
( cd "$SRC" && bash "$RUNNER_TEMP/step.sh" )
mkdir -p "$OUT"; cp -r "$RUNNER_TEMP/portwright/." "$OUT/"; cp "$GITHUB_OUTPUT" "$OUT/step-outputs.txt"; cp "$GITHUB_STEP_SUMMARY" "$OUT/job-summary.md"
echo "outputs:"; cat "$OUT/step-outputs.txt"; echo "report: $OUT/report.html"
