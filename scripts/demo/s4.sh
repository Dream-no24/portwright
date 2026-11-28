source "$(dirname "$0")/lib.sh"
title "Boot QNX 8.0 in QEMU and run cpptrace's own tests"
W=$HOME/work/cpptrace-demo-auto
run "cd $W && python3 $REPO/scripts/qemu-run.py --image ~/vm/output/disk-qemu --serve $W --log /tmp/demo-qemu.log --timeout 900 'sleep 20; mkdir -p /tmp/src/test/unit/lib; cd /tmp; curl -s --retry 10 --retry-connrefused -o /tmp/src/test/unit/lib/formatting.cpp http://10.0.2.2:8000/test/unit/lib/formatting.cpp; curl -s -o unittest http://10.0.2.2:8000/build/unittest; curl -s -o demo http://10.0.2.2:8000/build/demo; chmod +x unittest demo; uname -a' './unittest 2>&1 | tail -4' './demo 2>&1 | head -10' 'echo end' >/dev/null; tr -d '\r' < /tmp/demo-qemu.log | grep -aE 'QNX noname|PASSED|tests from|^#[0-9]+ ' | sed -E 's/ \\([0-9]+ ms total\\)//' | head -16"
