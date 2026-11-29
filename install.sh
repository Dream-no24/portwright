#!/usr/bin/env bash
# One-line install on Linux x86_64:  curl -fsSL https://raw.githubusercontent.com/Dream-no24/portwright/main/install.sh | bash
set -eo pipefail
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
python3 -m pip install --user -q "git+https://github.com/Dream-no24/portwright"
echo "portwright installed: $(python3 -m portwright.cli --help >/dev/null 2>&1 && echo ok)"
if [ ! -f "${QNX_SDP_ROOT:-$HOME/qnx800}/qnxsdp-env.sh" ]; then
  echo "QNX SDP 8.0 not found. Install it with your myQNX account (free non-commercial license):"
  echo "  curl -fsSL https://raw.githubusercontent.com/Dream-no24/portwright/main/scripts/setup-sdp.sh | bash"
fi
echo "Next: portwright-port <name> <git-url> <ref>   (see docs/CODELAB.md)"
