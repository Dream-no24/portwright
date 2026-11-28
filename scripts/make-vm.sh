#!/usr/bin/env bash
# Build the QNX 8.0 x86_64 QEMU test image used by qemu-run.py (data partition sized for test suites).
set -eo pipefail   # no -u: qnxsdp-env.sh reads unset variables
source "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" >/dev/null
mkdir -p ~/vm && cd ~/vm
mkqnximage --type=qemu --arch=x86_64 --ssh-ident=none --sshd-pregen=yes --data-size=${DATA_MB:-2048} --build > ~/vm-build.log 2>&1   # log outside ~/vm: mkqnximage refuses a non-empty, non-image directory
ls -la ~/vm/output/disk-qemu
