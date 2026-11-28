source "$(dirname "$0")/lib.sh"
title "An unmodified library on QNX 8.0: cpptrace"
W=$HOME/work/demo-cpptrace; rm -rf $W; git clone -q https://github.com/jeremy-rifkin/cpptrace.git $W; git -C $W checkout -q 91b6b78e408a8b1c0b7146c9034a03156c082da2
run "cd $W && cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=$REPO/toolchains/qnx-x86_64.cmake -DBUILD_TESTING=ON -DCPPTRACE_BUILD_TESTING=ON -DCPPTRACE_UNWIND_WITH_UNWIND=ON -DCPPTRACE_GET_SYMBOLS_WITH_LIBDWARF=ON >/dev/null 2>&1; cmake --build build -j2 -- -k 0 2>&1 | grep -E 'error' | sort | uniq -c | sort -rn | head -8"
run "cmake --build build -- -k 0 2>&1 | grep -c 'error:'"
