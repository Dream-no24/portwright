#!/usr/bin/env bash
# Follow docs/CODELAB.md steps 2-5 on a fresh codespace and record time + outcome per step.
set -o pipefail   # no -u: qnxsdp-env.sh reads unset variables
REPO="$(cd "$(dirname "$0")/.." && pwd)"; O="$REPO/logs/codelab-check"; mkdir -p $O; T=$O/timing.md
[ -n "${SKIP_SDP:-}" ] || { echo "| step | seconds | result |" > $T; echo "|---|---|---|" >> $T; }
step() { local name="$1"; shift; local s=$(date +%s); ( "$@" ) > "$O/$name.log" 2>&1; local rc=$?; echo "| $name | $(( $(date +%s)-s )) | rc=$rc |" >> $T; return $rc; }
[ -n "${SKIP_SDP:-}" ] && echo "| (rerun after script fix) | | |" >> $T
[ -n "${SKIP_SDP:-}" ] || step 2-env bash -c 'uname -m; qemu-system-x86_64 --version | head -1; nproc; df -h ~ | tail -1'
if [ -z "${SKIP_SDP:-}" ]; then
step 3-setup-sdp bash "$REPO/scripts/setup-sdp.sh"
if grep -q "not activated" $O/3-setup-sdp.log; then
  KEY=$(grep -oE '[0-9A-Z]{4}(-[0-9A-Z]{4}){4}' $O/3-setup-sdp.log | head -1)
  step 3b-activate ~/qnx/qnxsoftwarecenter/qnxsoftwarecenter_clt -myqnx.user="$QNX_USER" -myqnx.password="$QNX_PASSWORD" -activateLicenseKey "$KEY"
  step 3c-setup-sdp-again bash "$REPO/scripts/setup-sdp.sh"
fi
fi
unset QNX_PASSWORD
step 3d-check bash -c 'source ~/qnx800/qnxsdp-env.sh >/dev/null && qcc -V 2>&1 | head -5; du -sh ~/qnx800'
step 4a-hello-build bash -c 'source ~/qnx800/qnxsdp-env.sh >/dev/null; mkdir -p ~/cl && cd ~/cl && printf "#include <stdio.h>\n#include <sys/neutrino.h>\nint main(void){printf(\"Hello from QNX 8.0! chid=%%d\\\\n\", ChannelCreate(0));return 0;}\n" > hello.c && qcc -Vgcc_ntox86_64 -o hello hello.c && ls -la hello'
step 4b-make-vm bash "$REPO/scripts/make-vm.sh"
step 4c-hello-run bash -c "cd ~/cl && python3 $REPO/scripts/qemu-run.py --image ~/vm/output/disk-qemu --serve . --log hello.log 'sleep 20; cd /tmp && curl -s --retry 10 --retry-connrefused -O http://10.0.2.2:8000/hello && chmod +x hello && ./hello' 'echo end'; grep -a Hello hello.log"
step 5-spdlog bash "$REPO/scripts/autoport.sh" spdlog https://github.com/gabime/spdlog.git v1.x "-DSPDLOG_BUILD_TESTS=ON -DSPDLOG_BUILD_EXAMPLE=ON" "example/example"
cat $T
[ -n "${PORTWRIGHT_PUSH_LOGS:-}" ] || { echo "done (set PORTWRIGHT_PUSH_LOGS=1 to commit and push the logs)"; exit 0; }
cd "$REPO" && git add logs && git commit -qm "log: codelab check on a fresh codespace" && git pull -q --rebase && git push -q && echo pushed
