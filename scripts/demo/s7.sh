source "$(dirname "$0")/lib.sh"
title "Third library, no new rules, no human edits: spdlog"
run "cd $REPO && sed -n '1,12p' logs/auto-spdlog/AUTOPORT_REPORT.md"
run "cat targets/ports/spdlog/patches/auto-0001-portwright.patch"
