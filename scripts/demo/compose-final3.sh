#!/usr/bin/env bash
# Final cut v2: word-timed subtitles inside a bottom band (never over the screen), a one-command card, closing line.
# Inputs in $MEDIA: narration/qnx_*.flac, narration/words/qnx_*.json (recogniser word times), narration/qnx.json, results.png, command.png
set -o pipefail
OUT=${OUT:-$HOME/demo-out}; A="$(cd "$(dirname "$0")" && pwd)/assets"; MEDIA=${MEDIA:-/tmp/media}; HERE="$(cd "$(dirname "$0")" && pwd)"
W=${W:-1920}; H=${H:-1080}; BAND=${BAND:-144}; SW=$((H-BAND)); LEAD=0.4
VENC=${VENC:--c:v libx264 -preset slow -tune stillimage -crf 16 -pix_fmt yuv420p}
PADS=(0 1.2 1.0 1.0 1.2 1.2 1.0 1.2 1.0 2.0)
mkdir -p $OUT; : > $OUT/timing2.csv; START=0
seg() { # id input
  local id=$1 in=$2 a=$MEDIA/narration/$1.flac; local pad=${PAD:-1.0}
  local ad d t f
  ad=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $a); d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in")
  t=$(python3 -c "print(round(max($ad + $pad + $LEAD, $d/1.1), 2))"); f=$(python3 -c "print(max(1.0, $d/$t))")
  python3 "$HERE/mksubs2.py" $MEDIA/narration/qnx.json $id $MEDIA/narration/words/$id.json 0.0 $LEAD $OUT/sub_$id.ass $a > $OUT/sub_$id.report
  local SUBIN=(); local CH="[0:v]setpts=PTS/$f,scale=$W:$SW:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:($SW-ih)/2:color=0x111111,fps=30,tpad=stop_mode=clone:stop_duration=$t,trim=duration=$t[b0]"; local k=0
  while read -r ss ee pp; do k=$((k+1)); SUBIN+=(-loop 1 -t $t -i $pp); CH+=";[b$((k-1))][$k:v]overlay=0:$SW:enable='between(t,$ss,$ee)'[b$k]"; done < <(/tmp/oaw/pv/bin/python /tmp/oaw/ass2png.py $OUT/sub_$id.ass $OUT/sp_$id)
  ffmpeg -y -loglevel error -i "$in" "${SUBIN[@]}" -filter_complex "$CH" -map "[b$k]" -an $VENC $OUT/fin_$id.mp4
  t=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $OUT/fin_$id.mp4)  # real video length of this scene
  echo "$id,$START,$t,$ad" >> $OUT/timing2.csv; START=$(python3 -c "print(round($START+$t,2))")
}
still() { ffmpeg -y -loglevel error -loop 1 -t ${2:-8} -i "$1" -vf "scale=$W:$SW:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:($SW-ih)/2:color=0x111111,fps=30" $VENC "$3"; }
crop() { ffmpeg -y -loglevel error -loop 1 -t ${2:-7} -i "$1" -vf "crop=1400:787:40:40,scale=$W:$SW:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:($SW-ih)/2:color=0x111111,fps=30" $VENC "$3"; }
crop "$A/scene1_cpptrace_235.png" 6.5 $OUT/s1a.mp4; crop "$A/scene1_paho_1558.png" 6.5 $OUT/s1b.mp4
printf "file '%s'\n" $OUT/s1a.mp4 $OUT/s1b.mp4 > $OUT/s1.txt; ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/s1.txt -c copy $OUT/s1.mp4
ffmpeg -y -loglevel error -i $OUT/s8r_src.mp4 -vf "scale=$W:$SW:force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:($SW-ih)/2:color=0x111111,fps=30" $VENC $OUT/s8r.mp4
ffmpeg -y -loglevel error -sseof -0.5 -i $OUT/s8r.mp4 -frames:v 1 $OUT/last.png; still $OUT/last.png 3 $OUT/s9r.mp4
seg qnx_01 $OUT/s1.mp4; seg qnx_02c $OUT/s2c.mp4; seg qnx_02 $OUT/s2.mp4; seg qnx_03 $OUT/s3.mp4; seg qnx_04 $OUT/s4.mp4
seg qnx_05 $OUT/s5.mp4; seg qnx_06 $OUT/s6.mp4; seg qnx_07 $OUT/s7.mp4; seg qnx_08 $OUT/s8r.mp4; PAD=1.5 seg qnx_09 $OUT/s9r.mp4
ls $OUT/fin_*.mp4 | sed 's/.*fin_//' | sort -V >/dev/null
for id in qnx_01 qnx_02c qnx_02 qnx_03 qnx_04 qnx_05 qnx_06 qnx_07 qnx_08 qnx_09; do echo "file '$OUT/fin_$id.mp4'"; done > $OUT/fin2.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $OUT/fin2.txt -c copy $OUT/video_only.mp4
INS=(); FC=""; k=0; n=0
while IFS=, read -r id st t ad; do INS+=(-i $MEDIA/narration/$id.flac); ms=$(python3 -c "print(int(($st+$LEAD)*1000))"); FC+="[$k:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay=${ms}|${ms}[a$k];"; k=$((k+1)); done < $OUT/timing2.csv
MIX=""; for ((i=0;i<k;i++)); do MIX+="[a$i]"; done
ffmpeg -y -loglevel error "${INS[@]}" -filter_complex "${FC}${MIX}amix=inputs=$k:normalize=0:duration=longest[m]" -map "[m]" -c:a aac -b:a 192k $OUT/audio_all.m4a
ffmpeg -y -loglevel error -i $OUT/video_only.mp4 -i $OUT/audio_all.m4a -map 0:v -map 1:a -c:v copy -c:a copy -shortest $OUT/portwright-final2.mp4
ffprobe -v error -show_entries format=duration -of csv=p=0 $OUT/portwright-final2.mp4
