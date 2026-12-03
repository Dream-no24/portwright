#!/usr/bin/env bash
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; O="$REPO/logs/investigate"; S=$HOME/work/serve
python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $S --log $O/qemu2.log --timeout 600 --per-cmd-timeout 400 \
  "sleep 20; ls -ld /tmp; mkdir -p /data/var/tmp/real && cd /data/var/tmp/real && for f in spdlog-utests test_reconnect_ivl; do curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/\$f; chmod +x \$f; done; pwd" \
  "cd /data/var/tmp/real && ./test_reconnect_ivl 2>&1 | tail -5" \
  "cd /tmp && cp /data/var/tmp/real/test_reconnect_ivl . && ./test_reconnect_ivl 2>&1 | tail -3" \
  "cd /data/var/tmp/real && ./spdlog-utests '[rotating_logger]' > a.txt 2>&1; echo rot_only rc=\$?; tail -3 a.txt" \
  "cd /data/var/tmp/real && rm -rf logs; ./spdlog-utests > b.txt 2>&1; echo all_realdir rc=\$?; tail -3 b.txt" \
  "cd /data/var/tmp/real && ./spdlog-utests '~[rotating_logger]' > c.txt 2>&1; echo all_but_rotating rc=\$?; tail -3 c.txt" \
  "echo end"
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: investigate2" && git pull -q --rebase && git push -q && echo pushed
