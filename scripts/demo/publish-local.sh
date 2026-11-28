#!/usr/bin/env bash
# Move the draft video and stills to a private branch so they can be fetched locally (no public upload).
set -o pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; OUT=$HOME/demo-out; cd $REPO
git fetch -q origin; git worktree add -q /tmp/media -B demo-media origin/main 2>/dev/null || git worktree add -q /tmp/media -B demo-media
mkdir -p /tmp/media/media && cp $OUT/portwright-draft.mp4 $OUT/still_*.jpg /tmp/media/media/
cd /tmp/media && git add media && git commit -qm "draft demo video (private, not for upload)" && git push -q -f origin demo-media && echo pushed-media
