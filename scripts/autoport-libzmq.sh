#!/usr/bin/env bash
# Second target: portwright ports an UNMODIFIED libzmq checkout to QNX 8.0 by itself, then runs its test binaries on QEMU.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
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
  (cd $W/build/bin && for t in $(cat tests.txt); do echo "./$t >/dev/null 2>&1; echo RES $t \$?"; done) > "$OUT/cmds.txt"
  python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $W/build/bin --log "$OUT/qemu-tests.log" --timeout 900 --per-cmd-timeout 120 \
    "sleep 20; mkdir -p /tmp/z && cd /tmp/z && curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/tests.txt && for t in \$(cat tests.txt); do curl -s -O http://10.0.2.2:8000/\$t; chmod +x \$t; done; ls | wc -l" \
    --cmd-file "$OUT/cmds.txt"
  tr -d '\r' < "$OUT/qemu-tests.log" | grep -E "^RES test_" | awk '{ if($3==0) p++; else {f++; print "FAIL", $2, $3} } END { print "RESULT pass=" p+0, "fail=" f+0 }' > "$OUT/test-results.txt"
  grep -c "TIMEOUT cmd" "$OUT/qemu-tests.log" | sed 's/^/timeouts=/' >> "$OUT/test-results.txt"
fi
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: portwright autoport libzmq" && git pull -q --rebase && git push -q && echo pushed
