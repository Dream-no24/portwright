source "$(dirname "$0")/lib.sh"
title "Hand-written port vs portwright autoport (cpptrace)"
run "sed -n '/^| |/,/^$/p' $REPO/docs/CPPTRACE_HUMAN_VS_AUTO.md | cut -c1-108"
