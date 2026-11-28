source "$(dirname "$0")/lib.sh"
title "portwright autoport: rules first, every fix linked to QNX docs"
W=$HOME/work/cpptrace-demo-auto
printf '\033[1;32m$ bash scripts/autoport.sh cpptrace-demo <cpptrace@91b6b78> ...\033[0m\n'; sleep 1
cd $REPO && bash scripts/autoport.sh cpptrace-demo https://github.com/jeremy-rifkin/cpptrace.git 91b6b78e408a8b1c0b7146c9034a03156c082da2 "-DBUILD_TESTING=ON -DCPPTRACE_BUILD_TESTING=ON -DCPPTRACE_UNWIND_WITH_UNWIND=ON -DCPPTRACE_GET_SYMBOLS_WITH_LIBDWARF=ON -DCPPTRACE_DEMANGLE_WITH_CXXABI=ON -DCMAKE_CXX_FLAGS=-ffile-prefix-map=$W=/tmp/src" "" 2>&1 | grep -v "^pushed" | tail -2
run "sed -n '1,25p' logs/auto-cpptrace-demo/AUTOPORT_REPORT.md | cut -c1-108"
