#!/usr/bin/env bash
# Generic demo: bash scripts/autoport.sh <name> <git-url> <ref> "<extra cmake args>" "<test binaries glob under build/>"
# Ports an UNMODIFIED checkout with portwright (rules first, LLM fallback second), then runs the tests on QNX 8.0 QEMU.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
NAME=$1; URL=$2; REF=$3; CARGS=${4:-}; TGLOB=${5:-}
REPO="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$REPO/logs/auto-$NAME"; [ -n "${TEST_ONLY:-}" ] || rm -rf "$OUT"; mkdir -p "$OUT"
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
W=$HOME/work/$NAME-auto; if [ -z "${TEST_ONLY:-}" ]; then rm -rf $W; git clone -q "$URL" $W && git -C $W checkout -q "$REF"; git -C $W submodule update -q --init --depth 1 2>/dev/null; git -C $W rev-parse HEAD > "$OUT/upstream-commit.txt"
BUILD="rm -rf build && cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DCMAKE_BUILD_TYPE=Release $CARGS > build-configure.log 2>&1; cat build-configure.log; cmake --build build -j2 -- -k 0"
PY=${PY:-$HOME/.venv-pw/bin/python}; [ -x "$PY" ] || PY=python3
(cd "$REPO" && PYTHONPATH=src $PY -m portwright.autoport --src $W --build "$BUILD" --out "$OUT" --max-iter ${MAX_ITER:-8}) | tee "$OUT/summary.txt"
for f in "$OUT"/build-*.log; do
  grep -nE "fatal error|error:|^FAILED:|CMake Error|Could NOT find|Could not find|set to NOTFOUND|ninja: error|ninja: build stopped|undefined reference|Configuring incomplete|FATAL_ERROR" "$f" | head -80 > "$f.errors" || true
  # Preserve the archiver's missing-object message and the earlier compiler
  # errors when ninja stops on an archive step (the grep above cannot see them).
  PYTHONPATH="$REPO/src" "$PY" -m portwright.diaglog "$f" >> "$f.errors" 2>/dev/null || true
  echo "--- last 10 lines ---" >> "$f.errors"
  tail -10 "$f" >> "$f.errors"
done
fi
if [ -n "$TGLOB" ]; then
  (cd $W/build && ls -1 $TGLOB 2>/dev/null > tests.txt; find . -name "*.so*" \( -type f -o -type l \) | sed "s|^\./||" > libs.txt); cat $W/build/tests.txt > "$OUT/tests.txt"
  if [ -s $W/build/tests.txt ]; then
    (cd $W/build && for t in $(cat tests.txt); do echo "LD_LIBRARY_PATH=/tmp/t ${TEST_PREFIX:-} ./$(basename $t) ${TEST_ARGS:-} > /tmp/t/$(basename $t).out 2>&1; echo RES $(basename $t) \$?; grep -aE \"^\\[  (PASSED|FAILED) |tests? from .* ran|tests? passed|Tests:|FAIL|^not ok \" /tmp/t/$(basename $t).out | sed -E \"s/ \\([0-9.]+ m?s( total)?\\)//\" | head -60; echo TAP_OK \$(grep -ac \"^ok \" /tmp/t/$(basename $t).out) TAP_NOTOK \$(grep -ac \"^not ok \" /tmp/t/$(basename $t).out); tail -3 /tmp/t/$(basename $t).out"; done) > "$OUT/cmds.txt"
    python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $W/build --log "$OUT/qemu-tests.log" --timeout 900 --per-cmd-timeout ${TEST_TIMEOUT:-300} \
      "sleep 20; mkdir -p /tmp/t && cd /tmp/t && curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/tests.txt && curl -s -O http://10.0.2.2:8000/libs.txt; for l in \$(cat libs.txt); do curl -s -o \$(basename \$l) http://10.0.2.2:8000/\$l; done; for t in \$(cat tests.txt); do curl -s -o \$(basename \$t) http://10.0.2.2:8000/\$t; chmod +x \$(basename \$t); done; chmod -R a+rwX /tmp/t; ls -la" \
      --cmd-file "$OUT/cmds.txt"
    tr -d '\r' < "$OUT/qemu-tests.log" | grep -E "^RES |PASSED|FAILED|tests from .* ran" > "$OUT/test-results.txt"
  fi
fi
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs rules && git commit -qm "log: portwright autoport $NAME" && git pull -q --rebase && git push -q && echo pushed
