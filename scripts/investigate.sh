#!/usr/bin/env bash
# One QEMU session per question; logs go to logs/investigate/.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; O="$REPO/logs/investigate"; mkdir -p $O
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
S=$HOME/work/serve; rm -rf $S; mkdir -p $S
Z=$HOME/work/libzmq-auto; Z2=$HOME/work/libzmq-llm2-auto
q++ -Vgcc_ntox86_64 -D_QNX_SOURCE -I$Z/include $REPO/tools/probes/zmq_ipc_probe.cpp $Z/build/lib/libzmq.a -lsocket -o $S/zmq_ipc_probe > $O/probe-build.log 2>&1; echo probe_build=$? >> $O/probe-build.log
cp $HOME/work/spdlog-auto/build/tests/spdlog-utests $S/
cp $Z/build/bin/test_hwm_pubsub $S/hwm_rules; cp $Z2/build/bin/test_hwm_pubsub $S/hwm_llm; cp $Z/build/bin/test_reconnect_ivl $S/
G='sleep 20; mkdir -p /tmp/i && cd /tmp/i && for f in zmq_ipc_probe spdlog-utests hwm_rules hwm_llm test_reconnect_ivl; do curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/$f; chmod +x $f; done; ls'
python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $S --log $O/qemu.log --timeout 600 --per-cmd-timeout 600 \
  "$G" \
  "./zmq_ipc_probe" \
  "for i in 1 2 3; do ./hwm_rules > r.txt 2>&1; echo hwm_rules run\$i rc=\$?; grep -E 'FAIL|Tests' r.txt | head -3; ./hwm_llm > l.txt 2>&1; echo hwm_llm run\$i rc=\$?; grep -E 'FAIL|Tests' l.txt | head -3; done" \
  "./spdlog-utests -d yes > s.txt 2>&1; echo spdlog_all rc=\$?; tail -6 s.txt" \
  "./spdlog-utests --order rand --rng-seed 7 -d yes > s2.txt 2>&1; echo spdlog_rand rc=\$?; tail -4 s2.txt" \
  "./spdlog-utests '~[daily_logger]' > s3.txt 2>&1; echo spdlog_nodaily rc=\$?; tail -3 s3.txt" \
  "echo end"
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: investigate" && git pull -q --rebase && git push -q && echo pushed
