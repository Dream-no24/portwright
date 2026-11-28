#!/usr/bin/env bash
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; O="$REPO/logs/debug"; mkdir -p $O
G='sleep 20; mkdir -p /tmp/d && cd /tmp/d && curl -s --retry 10 --retry-connrefused --retry-delay 3'
python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $HOME/work/libzmq-auto/build/bin --log $O/libzmq-fails.log --timeout 600 --per-cmd-timeout 200 \
  "$G -O http://10.0.2.2:8000/test_reconnect_ivl -O http://10.0.2.2:8000/test_system; chmod +x test_*" \
  "./test_reconnect_ivl 2>&1 | tail -15" "./test_system 2>&1 | tail -15" "ulimit -a"
python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $HOME/work/spdlog-auto/build/tests --log $O/spdlog-crash.log --timeout 600 --per-cmd-timeout 400 \
  "$G -O http://10.0.2.2:8000/spdlog-utests; chmod +x spdlog-utests; ./spdlog-utests --list-tests 2>&1 | tail -3" \
  "./spdlog-utests --list-test-names-only > names.txt 2>&1; wc -l names.txt; while IFS= read -r n; do [ -z \"\$n\" ] && continue; ./spdlog-utests \"\$n\" > o.txt 2>&1; r=\$?; [ \$r -ne 0 ] && { echo \"CRASH_OR_FAIL rc=\$r :: \$n\"; tail -4 o.txt; }; done < names.txt; echo SCAN_DONE"
cd "$REPO" && git add logs && git commit -qm "log: debug failures" && git pull -q --rebase && git push -q && echo pushed
