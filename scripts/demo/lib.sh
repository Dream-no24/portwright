title() { printf '\n\033[1;36m== %s ==\033[0m\n\n' "$*"; sleep 1.5; }
run() { printf '\033[1;32m$ %s\033[0m\n' "$*"; sleep 0.8; eval "$@"; sleep ${HOLD:-4}; }
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; source ~/qnx800/qnxsdp-env.sh >/dev/null 2>&1
