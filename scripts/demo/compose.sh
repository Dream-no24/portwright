#!/usr/bin/env bash
# Build a <3 min draft video from scene clips: each clip is time-fitted to its slot; sped-up clips get an "xN" badge;
# every scene gets a burned-in caption (no music, no voice in this draft).
set -o pipefail
OUT=$HOME/demo-out; A="$(cd "$(dirname "$0")" && pwd)/assets"; F=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
[ -f $F ] || sudo apt-get install -y -qq fonts-dejavu-core >/dev/null
W=1280; H=720
cap() { printf '%s' "$1" | sed "s/'/\\\\'/g; s/:/\\\\:/g"; }
seg() { # name input target_seconds caption
  local n=$1 in=$2 t=$3 c="$(cap "$4")" d f badge=""
  [ -s "$in" ] || { echo "missing $in"; return; }
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in"); f=$(python3 -c "print(max(1.0, $d/$t))")
  python3 -c "import sys; sys.exit(0 if $f>1.3 else 1)" && badge=",drawtext=fontfile=$F:text='x$(python3 -c "print(round($f))")':x=w-tw-20:y=20:fontsize=34:fontcolor=yellow:box=1:boxcolor=black@0.6"
  ffmpeg -y -loglevel error -i "$in" -t $(python3 -c "print($t*$f)") -vf "setpts=PTS/$f,scale=$W:$H:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:(oh-ih)/2:color=0x272822,fps=30,drawtext=fontfile=$F:text='$c':x=(w-tw)/2:y=h-60:fontsize=28:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=12$badge" -an -c:v libx264 -preset veryfast -crf 26 $OUT/seg_$n.mp4
}
# scene 1: three issue screenshots, 5 s each
for i in cpptrace_235 libzmq_4150 paho_1558; do ffmpeg -y -loglevel error -loop 1 -t 5 -i $A/scene1_$i.png -vf "scale=$W:$H,fps=30" -c:v libx264 -preset veryfast -crf 26 -pix_fmt yuv420p $OUT/s1_$i.mp4; done
printf "file '%s'\n" $OUT/s1_cpptrace_235.mp4 $OUT/s1_libzmq_4150.mp4 $OUT/s1_paho_1558.mp4 > $OUT/s1.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/s1.txt -c copy $OUT/s1.mp4
seg 1 $OUT/s1.mp4 15 "Developers keep asking: does it build on QNX?"
seg 2 $OUT/s2.mp4 15 "An unmodified library fails on QNX 8.0"
seg 3 $OUT/s3.mp4 35 "portwright: build, match each error to a documented QNX rule, patch, rebuild"
seg 4 $OUT/s4.mp4 25 "Boot QNX 8.0 in QEMU and run cpptrace's own tests: 155/155 pass"
seg 5 $OUT/s5.mp4 15 "Hand-written port: 14 files. portwright: 9 files, no human edits"
seg 6 $OUT/s6.mp4 25 "No rule fits? Any LLM proposes; a fix is kept only if the QNX build improves"
seg 7 $OUT/s7.mp4 18 "spdlog: no new rules, no human edits, builds in 3 iterations"
seg 8 $OUT/s8.mp4 20 "Reviewable patches, rules with QNX doc links, upstream PR drafts"
ls $OUT/seg_*.mp4 | sort -V | sed "s/^/file '/; s/$/'/" > $OUT/all.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/all.txt -c copy $OUT/portwright-draft.mp4
ffprobe -v error -show_entries format=duration -of csv=p=0 $OUT/portwright-draft.mp4
for n in 1 2 3 4 5 6 7 8; do ffmpeg -y -loglevel error -ss $(python3 -c "print(min(6, float('$(ffprobe -v error -show_entries format=duration -of csv=p=0 $OUT/seg_$n.mp4)')-1))") -i $OUT/seg_$n.mp4 -frames:v 1 -vf scale=960:-1 $OUT/still_$n.jpg; done
rm -f $OUT/s1_*.mp4 $OUT/*.gif $OUT/*.cast
du -sh $OUT
