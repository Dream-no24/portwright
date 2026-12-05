#!/usr/bin/env bash
# Build examples/ipc-cjson/ipc_demo.c against the cJSON that portwright just ported and run it on QNX 8.0 in QEMU (real console timeline recorded).
cd "$(dirname "$0")/../.."; REPO=$PWD; source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null; W=$HOME/work/cjson-auto; S=/tmp/ipcserve; rm -rf $S; mkdir -p $S logs/ipc-demo
LIB=$(find $W/build -name "libcjson.a" | head -1); echo "lib: $LIB"
qcc -Vgcc_ntox86_64 -o $S/ipc_demo examples/ipc-cjson/ipc_demo.c -I$W $LIB -lm 2>&1 | tee logs/ipc-demo/build.log; ls -la $S/ipc_demo
python3 scripts/qemu-run.py --image ~/vm/output/disk-qemu --serve $S --log logs/ipc-demo/qemu-run.log --timeout 600 --per-cmd-timeout 120 \
  "sleep 15; cd /tmp && curl -s --retry 10 --retry-connrefused --retry-delay 3 -O http://10.0.2.2:8000/ipc_demo && chmod +x ipc_demo && uname -a && ./ipc_demo; echo rc=\$?"
tr -d '\r' < logs/ipc-demo/qemu-run.log | grep -a -E "server:|client:|ipc_demo|QNX noname|rc=" | head -20
