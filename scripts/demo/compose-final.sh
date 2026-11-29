#!/usr/bin/env bash
# Final cut: burned-in English subtitles (script text verbatim, max two lines); each scene lasts as long as its narration line (+ breathing room); the screen clip is sped up
# or held on its last frame to fit. Narration files come from the private demo-media branch (narration/*.flac).
# Optional: $MEDIA/results.png replaces scene 8's picture with the results table.
set -o pipefail
OUT=$HOME/demo-out; A="$(cd "$(dirname "$0")" && pwd)/assets"; MEDIA=${MEDIA:-/tmp/media}; F=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
W=1280; H=720; PADS=(0 1.2 1.0 1.2 1.2 1.0 1.2 1.0 2.5)
cap() { local f=$OUT/cap_$RANDOM.txt; printf '%s' "$1" > $f; echo $f; }
seg() { # n input caption
  local n=$1 in=$2 c="$(cap "$3")" a=$MEDIA/narration/qnx_0$1.flac d t f
  local ad=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $a)
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in")
  # scene lasts as long as the narration, and long enough that the screen clip is sped up at most 1.1x
  t=$(python3 -c "print(round(max($ad + ${PADS[$n]} + 0.4, $d/1.1), 2))"); f=$(python3 -c "print(max(1.0, $d/$t))")
  python3 "$(dirname "$0")/mksubs.py" $MEDIA/narration/qnx.json qnx_0$n $ad 0.4 $OUT/sub_$n.ass >/dev/null
  ffmpeg -y -loglevel error -i "$in" -i "$a" -filter_complex \
    "[0:v]setpts=PTS/$f,scale=$W:$((H-120)):force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:(oh-ih-120)/2:color=0x111111,fps=30,tpad=stop_mode=clone:stop_duration=$t,trim=duration=$t,subtitles=$OUT/sub_$n.ass[v];[1:a]adelay=400|400,apad,atrim=duration=$t,aformat=sample_rates=48000:channel_layouts=stereo[a]" \
    -map "[v]" -map "[a]" -c:v libx264 -preset veryfast -crf 24 -pix_fmt yuv420p -c:a aac -b:a 160k $OUT/fin_$n.mp4
  echo "qnx_0$n,$START,$t,$(python3 -c "print(round($d/$f,2))"),$f" >> $OUT/timing.csv; START=$(python3 -c "print(round($START+$t,2))")
}
START=0; echo "line,start_s,length_s,screen_clip_s,speedup" > $OUT/timing.csv
still() { ffmpeg -y -loglevel error -loop 1 -t ${2:-8} -i "$1" -vf "scale=$W:$H:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:(oh-ih)/2:color=white,fps=30" -c:v libx264 -preset veryfast -crf 24 -pix_fmt yuv420p "$3"; }
# scene 1: the issues that ask for QNX support
still $A/scene1_cpptrace_235.png 7 $OUT/s1a.mp4; still $A/scene1_paho_1558.png 7 $OUT/s1b.mp4
printf "file '%s'\n" $OUT/s1a.mp4 $OUT/s1b.mp4 > $OUT/s1.txt; ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/s1.txt -c copy $OUT/s1.mp4
S8=$OUT/s8.mp4; [ -f $MEDIA/results.png ] && { still $MEDIA/results.png 20 $OUT/s8r.mp4; S8=$OUT/s8r.mp4; }
seg 1 $OUT/s1.mp4 "Developers keep asking: does it build on QNX?"
seg 2 $OUT/s2.mp4 "An unmodified library fails on QNX 8.0"
seg 3 $OUT/s3.mp4 "Each error matched to a documented QNX rule, patched, rebuilt"
seg 4 $OUT/s4.mp4 "QNX 8.0 in QEMU runs cpptrace's own tests: 155/155 pass"
seg 5 $OUT/s5.mp4 "Hand-written port: 14 files. portwright: 9 files, no human edits"
seg 6 $OUT/s6.mp4 "No rule fits? An LLM proposes; kept only if the build improves"
seg 7 $OUT/s7.mp4 "spdlog: no new rules, no human edits, builds in 3 iterations"
seg 8 $S8 "${CAP8:-Reviewable patches, QNX doc links, upstream pull requests}"
ls $OUT/fin_*.mp4 | sort -V | sed "s/^/file '/; s/$/'/" > $OUT/fin.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/fin.txt -c copy $OUT/portwright-final.mp4
ffprobe -v error -show_entries format=duration -of csv=p=0 $OUT/portwright-final.mp4
rm -f $OUT/cap_*.txt $OUT/sub_*.ass $OUT/s1a.mp4 $OUT/s1b.mp4 $OUT/s8r.mp4
