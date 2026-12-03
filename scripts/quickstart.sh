#!/usr/bin/env bash
# One command in a fresh GitHub Codespace: install QNX SDP 8.0 with YOUR free license, boot QNX 8.0 in QEMU,
# port cpptrace with no human edits and run its own tests on QNX. Takes about 25 minutes.
# The QNX license is never stored or redistributed; it is used only through your own myQNX account.
# Usage: QNX_USER=you@example.com bash scripts/quickstart.sh     (prompts for the myQNX password)
set -eo pipefail
cd "$(dirname "$0")/.."
[ -f "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" ] || bash scripts/setup-sdp.sh
[ -f "$HOME/vm/output/disk-qemu" ] || bash scripts/make-vm.sh
bash scripts/autoport-cpptrace.sh
python3 -m portwright.htmlreport logs/auto-cpptrace -o cpptrace-port-record.html --name cpptrace 2>/dev/null || true
echo; echo "Done. Port record: logs/auto-cpptrace/AUTOPORT_REPORT.md and cpptrace-port-record.html"
echo "A pre-recorded run of the same steps is in logs/auto-cpptrace/ and docs/reports/cpptrace.html"
