#!/usr/bin/env bash
# Re-run only the QEMU test stage for the already autoported libzmq tree.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$REPO/logs/auto-libzmq"; W=$HOME/work/libzmq-auto
sed -n '/^if ls/,/^fi$/p' "$REPO/scripts/autoport-libzmq.sh" > /tmp/stage.sh
REPO="$REPO" OUT="$OUT" W="$W" bash -c "REPO=$REPO; OUT=$OUT; W=$W; source /tmp/stage.sh"
cat "$OUT/test-results.txt"
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: libzmq qemu tests" && git pull -q --rebase && git push -q && echo pushed
