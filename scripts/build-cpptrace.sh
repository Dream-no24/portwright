#!/usr/bin/env bash
# Cross-build cpptrace for QNX 8.0 x86_64 with the patches in targets/ports/cpptrace/patches.
# Usage: bash scripts/build-cpptrace.sh <run-id>
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
mkdir -p "$(cd "$(dirname "$0")/.." && pwd)/logs"; RUN="${1:-r$(date +%H%M)}"; REPO="$(cd "$(dirname "$0")/.." && pwd)"; LOG="$REPO/logs/cpptrace-$RUN.log"
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
UP=91b6b78e408a8b1c0b7146c9034a03156c082da2
W=$HOME/work; mkdir -p $W; cd $W
[ -d cpptrace ] || git clone -q https://github.com/jeremy-rifkin/cpptrace.git
cd cpptrace && git checkout -q -f $UP && git clean -qfdx
for p in "$REPO"/targets/ports/cpptrace/patches/*.patch; do [ -f "$p" ] && { git apply --whitespace=nowarn "$p" && echo "applied $(basename $p)" || echo "FAILED to apply $(basename $p)"; }; done > "$LOG" 2>&1
{
echo "== configure"; date
cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE="$REPO/toolchains/qnx-${ARCH:-x86_64}.cmake" -DCMAKE_BUILD_TYPE=Debug \
  -DBUILD_TESTING=ON -DCPPTRACE_BUILD_TESTING=ON -DCPPTRACE_UNWIND_WITH_UNWIND=ON -DCPPTRACE_GET_SYMBOLS_WITH_LIBDWARF=ON \
  -DCPPTRACE_DEMANGLE_WITH_CXXABI=ON ${EXTRA_CMAKE:-} 2>&1 | tail -60
echo "== probe"; I=$QNX_TARGET/usr/include; grep -n "_Unwind_Backtrace\|^#if\|^# *if\|^#include" $I/unwind.h | head -25; grep -rln "_Unwind_Backtrace" $I | head; ls $QNX_TARGET/x86_64/lib/libgcc_s* $QNX_TARGET/x86_64/usr/lib/libunwind* $QNX_TARGET/x86_64/lib/libunwind* 2>&1 | head; grep -n "dl_iterate_phdr" $I/sys/link.h $I/link.h 2>&1 | head -3
echo "== unwind check"; grep -B2 -A25 "has_unwind" build/CMakeFiles/CMakeConfigureLog.yaml 2>/dev/null | grep -E "error|Error|stdout|unwind" | head -20
echo "== build"; cmake --build build -j2 -- -k 0 > build/full-build.log 2>&1; echo build_rc=$?
grep -E "error:|Error |undefined reference|FAILED:" build/full-build.log | sort | uniq -c | sort -rn | head -80
echo "== build tail"; tail -40 build/full-build.log
echo "== result (ARCH=${ARCH:-x86_64})"; file build/unittest build/demo 2>&1 | cut -c1-160; find build -maxdepth 3 -type f -perm -u+x -newer CMakeLists.txt ! -name "*.so*" ! -name "*.sh" | head -20; date
} >> "$LOG" 2>&1
grep -c "error:" "$LOG" | sed 's/^/error_lines=/' >> "$LOG"
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: cpptrace build $RUN" && git pull -q --rebase && git push -q && echo "pushed $LOG"
