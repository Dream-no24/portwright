#!/usr/bin/env bash
# Demo: portwright ports an UNMODIFIED cpptrace checkout to QNX 8.0 by itself, then runs its tests on QEMU.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$REPO/logs/auto-cpptrace"; mkdir -p "$OUT"
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
UP=91b6b78e408a8b1c0b7146c9034a03156c082da2; W=$HOME/work/cpptrace-auto
rm -rf $W; git clone -q https://github.com/jeremy-rifkin/cpptrace.git $W && git -C $W checkout -q $UP
BUILD="rm -rf build && cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON -DCPPTRACE_BUILD_TESTING=ON -DCPPTRACE_UNWIND_WITH_UNWIND=ON -DCPPTRACE_GET_SYMBOLS_WITH_LIBDWARF=ON -DCPPTRACE_DEMANGLE_WITH_CXXABI=ON -DCMAKE_CXX_FLAGS=-ffile-prefix-map=$W=/tmp/src > /dev/null && cmake --build build -j2 -- -k 0"
PY=${PY:-$HOME/.venv-pw/bin/python}; [ -x "$PY" ] || PY=python3
(cd "$REPO" && PYTHONPATH=src $PY -m portwright.autoport --src $W --build "$BUILD" --out "$OUT" --max-iter 6) | tee "$OUT/summary.txt"
for f in "$OUT"/build-*.log; do grep -E "error:|FAILED:" "$f" | sort | uniq -c | sort -rn | head -40 > "$f.errors"; tail -5 "$f" >> "$f.errors"; rm -f "$f"; done
if [ -x $W/build/unittest ]; then
  python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $W --log "$OUT/qemu-tests.log" --timeout 1500 \
    "sleep 20; mkdir -p /tmp/src/test/unit/lib && cd /tmp && curl -s --retry 10 --retry-connrefused --retry-delay 3 -o /tmp/src/test/unit/lib/formatting.cpp http://10.0.2.2:8000/test/unit/lib/formatting.cpp && for f in unittest demo; do curl -s --retry 5 -o \$f http://10.0.2.2:8000/build/\$f; chmod +x \$f; done" \
    "./unittest 2>&1 | grep -E \"PASSED|FAILED|tests from .* ran\"" "./demo 2>&1 | head -12"
fi
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: portwright autoport cpptrace" && git pull -q --rebase && git push -q && echo pushed
