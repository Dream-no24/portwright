#!/usr/bin/env bash
# Record each demo scene as a terminal cast (asciinema) and render it to GIF/MP4 (agg + ffmpeg).
# Real commands only; long builds are recorded in full and sped up in editing (label "x8" on screen).
# Usage: bash scripts/demo/record.sh [scene...]   (default: all)
set -uo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; OUT=$HOME/demo-out; mkdir -p $OUT
command -v asciinema >/dev/null || sudo apt-get install -y -qq asciinema >/dev/null || pip install -q --user --break-system-packages asciinema
command -v agg >/dev/null || { curl -sL -o /tmp/agg https://github.com/asciinema/agg/releases/latest/download/agg-x86_64-unknown-linux-gnu && chmod +x /tmp/agg && sudo mv /tmp/agg /usr/local/bin/agg; }
command -v ffmpeg >/dev/null || sudo apt-get install -y -qq ffmpeg >/dev/null
SCENES=${*:-"s2 s3 s4 s5 s6 s7 s8"}
for s in $SCENES; do
  asciinema rec -q --overwrite --cols 96 --rows 26 -c "bash $REPO/scripts/demo/$s.sh" $OUT/$s.cast
  agg --font-size 26 --idle-time-limit 4 --theme monokai --speed ${SPEED:-1} $OUT/$s.cast $OUT/$s.gif
  ffmpeg -y -loglevel error -i $OUT/$s.gif -movflags faststart -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" $OUT/$s.mp4
  echo "scene $s -> $OUT/$s.mp4"
done
