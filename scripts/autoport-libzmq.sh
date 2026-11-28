#!/usr/bin/env bash
# Second target: portwright ports an UNMODIFIED libzmq checkout to QNX 8.0 by itself, then runs its test binaries on QEMU.
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$REPO/logs/auto-libzmq"; mkdir -p "$OUT"
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
UP=46493370217ac135246617fa2f6ac819d8b61bfc; W=$HOME/work/libzmq-auto
rm -rf $W; git clone -q https://github.com/zeromq/libzmq.git $W && git -C $W checkout -q $UP
BUILD="rm -rf build && cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=ON -DBUILD_SHARED=OFF -DBUILD_STATIC=ON -DWITH_LIBSODIUM=OFF -DWITH_LIBBSD=OFF -DWITH_DOCS=OFF -DENABLE_CURVE=OFF > /dev/null && cmake --build build -j2 -- -k 0"
PY=${PY:-$HOME/.venv-pw/bin/python}; [ -x "$PY" ] || PY=python3
(cd "$REPO" && PYTHONPATH=src $PY -m portwright.autoport --src $W --build "$BUILD" --out "$OUT" --max-iter 6) | tee "$OUT/summary.txt"
for f in "$OUT"/build-*.log; do grep -E "error:|FAILED:|undefined reference" "$f" | sort | uniq -c | sort -rn | head -40 > "$f.errors"; tail -5 "$f" >> "$f.errors"; rm -f "$f"; done
if ls $W/build/bin/test_* >/dev/null 2>&1; then
  (cd $W/build/bin && ls test_* > tests.txt; wc -l < tests.txt > "$OUT/test-count.txt")
  python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $W/build/bin --log "$OUT/qemu-tests.log" --timeout 3000 \
    "sleep 20; mkdir -p /tmp/z && cd /tmp/z && curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/tests.txt && for t in \$(cat tests.txt); do curl -s -O http://10.0.2.2:8000/\$t; chmod +x \$t; done; ls | wc -l" \
    "P=0; F=0; for t in \$(cat tests.txt); do ./\$t >/dev/null 2>&1 & p=\$!; (sleep 90; kill -9 \$p 2>/dev/null) & w=\$!; wait \$p; rc=\$?; kill \$w 2>/dev/null; if [ \$rc -eq 0 ]; then P=\$((P+1)); else F=\$((F+1)); echo FAIL \$t rc=\$rc; fi; done; echo RESULT pass=\$P fail=\$F"
fi
cd "$REPO" && git add logs && git commit -qm "log: portwright autoport libzmq" && git pull -q --rebase && git push -q && echo pushed
