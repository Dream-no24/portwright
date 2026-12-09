#!/usr/bin/env bash
# Unattended QNX SDP 8.0 install on an x86_64 Linux host (Ubuntu 24.04 / GitHub Codespaces).
# Requires a myQNX account with a deployed QNX SDP 8.0 license (free non-commercial license works).
# Credentials are read from the environment or prompted; they are never written to disk.
# Docs: https://www.qnx.com/developers/docs/qsc/com.qnx.doc.qsc.user_guide/topic/commandline_qsc.html
set -eo pipefail
QNX_USER="${QNX_USER:-}"; [ -n "$QNX_USER" ] || read -rp "myQNX email: " QNX_USER
QNX_PASSWORD="${QNX_PASSWORD:-}"; [ -n "$QNX_PASSWORD" ] || { read -rsp "myQNX password: " QNX_PASSWORD; echo; }
QSC_URL="https://www.qnx.com/download/download/79441/qnx-setup-2.0.4-202501021438-linux.run"
DEST="${QNX_SDP_ROOT:-$HOME/qnx800}"
WORK="$(mktemp -d)"; JAR="$WORK/cookies"; trap 'rm -rf "$WORK"' EXIT
if [ ! -x "$HOME/qnx/qnxsoftwarecenter/qnxsoftwarecenter_clt" ]; then
  echo "[1/3] downloading QNX Software Center (Linux host, ~100 MB)"
  curl -fsS -c "$JAR" -b "$JAR" -o /dev/null https://www.qnx.com/account/login.html
  curl -fsS -c "$JAR" -b "$JAR" -o /dev/null --data-urlencode "userlogin=$QNX_USER" --data-urlencode "password=$QNX_PASSWORD" \
       -d "UseCookie=1&returnaddress=&x=1&y=1" https://www.qnx.com/account/login.html
  curl -fsSL --retry 5 --retry-all-errors --connect-timeout 30 -c "$JAR" -b "$JAR" -o "$WORK/qsc.run" "$QSC_URL"
  head -c 4 "$WORK/qsc.run" | grep -q . || { echo "download failed"; exit 1; }
  chmod +x "$WORK/qsc.run"
  "$WORK/qsc.run" force-override disable-auto-start agree-to-license-terms "$HOME/qnx"
fi
CLT="$HOME/qnx/qnxsoftwarecenter/qnxsoftwarecenter_clt"
echo "[2/3] installing QNX SDP 8.0 baseline into $DEST"
"$CLT" -myqnx.user="$QNX_USER" -myqnx.password="$QNX_PASSWORD" -syncLicenseKeys || true
# A new host must activate the license once (counts as one activation of your license; see README > GitHub Action).
[ -n "${QNX_LICENSE_KEY:-}" ] && "$CLT" -myqnx.user="$QNX_USER" -myqnx.password="$QNX_PASSWORD" -activateLicenseKey "$QNX_LICENSE_KEY" >/dev/null
KEYRE='[0-9A-Z]{4}(-[0-9A-Z]{4}){4}'
install_sdp() {  # prints the install log with license keys masked
  "$CLT" -myqnx.user="$QNX_USER" -myqnx.password="$QNX_PASSWORD" -cleanInstall -mirrorBaseline qnx800 -installBaseline com.qnx.qnx800 -destination "$DEST" 2>&1 \
    | tee "$WORK/install.raw" | sed -E "s/$KEYRE/XXXX-XXXX-XXXX-XXXX-XXXX/g"
  return "${PIPESTATUS[0]}"
}
if ! install_sdp; then
  KEY=$(grep -E -o "$KEYRE" "$WORK/install.raw" | head -1)
  if grep -q "not activated" "$WORK/install.raw" && [ -n "$KEY" ]; then
    echo "[2b] license key is not activated on this machine: activating it (uses one activation of YOUR license)"
    "$CLT" -myqnx.user="$QNX_USER" -myqnx.password="$QNX_PASSWORD" -activateLicenseKey "$KEY" > /dev/null
    install_sdp
  elif grep -qiE "ConnectTimeout|timed out|Unable to read repository" "$WORK/install.raw"; then
    for try in 2 3; do
      echo "[2r] transient network timeout during SDP download; retrying ($try/3) in 10s..."
      sleep 10
      install_sdp && break || true
    done
    test -f "$DEST/qnxsdp-env.sh" || { echo "SDP install failed after retries (see output above)"; exit 1; }
  else
    echo "SDP install failed (see output above)"; exit 1
  fi
fi
echo "[3/3] done. Next: source $DEST/qnxsdp-env.sh && qcc -V"
du -sh "$DEST" || true
