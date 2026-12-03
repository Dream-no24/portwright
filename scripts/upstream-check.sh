#!/usr/bin/env bash
# Verify the hand-cleaned upstream PR branches: QNX 8.0 cross build + the library's own tests on QEMU,
# plus a native Linux build/test of the same branch (other-platform regression check).
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$REPO/logs/upstream-check"; mkdir -p "$OUT"
W=$HOME/work/up; mkdir -p $W
WHAT="${1:-cpptrace libzmq}"
for lib in $WHAT; do case $lib in
cpptrace)
  S=$W/cpptrace; rm -rf $S; git clone -q -b qnx-support https://github.com/Dream-no24/cpptrace.git $S; git -C $S log -1 --format='%H %s' > $OUT/cpptrace-commit.txt
  ( source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null; cd $S
    cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DCMAKE_BUILD_TYPE=Debug -DCPPTRACE_BUILD_TESTING=ON \
      -DCPPTRACE_UNWIND_WITH_UNWIND=ON -DCPPTRACE_GET_SYMBOLS_WITH_LIBDWARF=ON -DCPPTRACE_DEMANGLE_WITH_CXXABI=ON -DCMAKE_CXX_FLAGS=-ffile-prefix-map=$S=/tmp/src > $OUT/cpptrace-qnx-configure.log 2>&1
    cmake --build build -j2 > $OUT/cpptrace-qnx-build.log 2>&1; echo "qnx_build_rc=$?" > $OUT/cpptrace-summary.txt )
  grep -E "error:" $OUT/cpptrace-qnx-build.log | head -20 >> $OUT/cpptrace-summary.txt; tail -3 $OUT/cpptrace-qnx-build.log > $OUT/cpptrace-qnx-build.tail; rm -f $OUT/cpptrace-qnx-build.log
  if [ -x $S/build/unittest ]; then
    python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $S --log "$OUT/cpptrace-qemu.log" --timeout 1500 \
      "sleep 20; mkdir -p /tmp/src/test/unit/lib && cd /tmp && curl -s --retry 10 --retry-connrefused --retry-delay 3 -o /tmp/src/test/unit/lib/formatting.cpp http://10.0.2.2:8000/test/unit/lib/formatting.cpp && for f in unittest demo; do curl -s --retry 5 -o \$f http://10.0.2.2:8000/build/\$f; chmod +x \$f; done" \
      "./unittest 2>&1 | grep -E \"PASSED|FAILED|tests from .* ran\" | sed -E 's/ \\([0-9]+ ms total\\)//'" "./demo 2>&1 | head -12"
    tr -d '\r' < $OUT/cpptrace-qemu.log | grep -E "PASSED|FAILED|tests from" >> $OUT/cpptrace-summary.txt
  fi ;;
libzmq)
  S=$W/libzmq; rm -rf $S; git clone -q -b qnx8-cmake https://github.com/Dream-no24/libzmq.git $S; git -C $S log -1 --format='%H %s' > $OUT/libzmq-commit.txt
  ( source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null; cd $S
    cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=ON -DBUILD_SHARED=OFF -DBUILD_STATIC=ON \
      -DWITH_LIBSODIUM=OFF -DWITH_LIBBSD=OFF -DWITH_DOCS=OFF -DENABLE_CURVE=OFF > $OUT/libzmq-qnx-configure.log 2>&1
    cmake --build build -j2 -- -k 0 > $OUT/libzmq-qnx-build.log 2>&1; echo "qnx_build_rc=$?" > $OUT/libzmq-summary.txt )
  grep -E "error:|undefined reference" $OUT/libzmq-qnx-build.log | sort | uniq -c | sort -rn | head -20 >> $OUT/libzmq-summary.txt; rm -f $OUT/libzmq-qnx-build.log
  grep -i "strlcpy" $OUT/libzmq-qnx-configure.log >> $OUT/libzmq-summary.txt
  if ls $S/build/bin/test_* >/dev/null 2>&1; then
    (cd $S/build/bin && ls test_* > tests.txt; for t in $(cat tests.txt); do echo "./$t >/dev/null 2>&1; echo RES $t \$?"; done) > "$OUT/libzmq-cmds.txt"
    python3 "$REPO/scripts/qemu-run.py" --image ~/vm/output/disk-qemu --serve $S/build/bin --log "$OUT/libzmq-qemu.log" --timeout 900 --per-cmd-timeout 120 \
      "sleep 20; mkdir -p /tmp/z && cd /tmp/z && curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/tests.txt && for t in \$(cat tests.txt); do curl -s -O http://10.0.2.2:8000/\$t; chmod +x \$t; done; ls | wc -l" \
      --cmd-file "$OUT/libzmq-cmds.txt"
    tr -d '\r' < "$OUT/libzmq-qemu.log" | grep -E "^RES test_" | awk '{ if($3==0) p++; else if($3==77) s++; else {f++; print "FAIL", $2, $3} } END { print "QEMU pass=" p+0, "skip77=" s+0, "fail=" f+0 }' >> $OUT/libzmq-summary.txt
  fi
  # native Linux regression check of the same branch
  N=$W/libzmq-linux; rm -rf $N; cp -r $S $N; rm -rf $N/build
  (cd $N && cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=ON -DWITH_DOCS=OFF > /dev/null 2>&1 && cmake --build build -j2 > $OUT/libzmq-linux-build.log 2>&1; echo "linux_build_rc=$?" >> $OUT/libzmq-summary.txt
   cd build && timeout 1500 ctest -j2 --timeout 120 2>&1 | tail -25 > $OUT/libzmq-linux-ctest.txt); rm -f $OUT/libzmq-linux-build.log; tail -3 $OUT/libzmq-linux-ctest.txt >> $OUT/libzmq-summary.txt ;;
esac; done
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: upstream-check $WHAT" && git pull -q --rebase && git push -q && echo pushed
