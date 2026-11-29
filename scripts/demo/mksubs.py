"""Write one .ass subtitle file per narration line: the script text verbatim, split into chunks of at most
two lines, each shown for a share of the line's audio proportional to its length.
Usage: python3 mksubs.py qnx.json <line-id> <audio-seconds> <delay-seconds> <out.ass>"""
import json, re, sys

MAXC = 96  # characters per chunk (two lines of ~48 at this size)

def chunks(text):
    parts = re.split(r"(?<=[.!?:;,])\s+", text.strip())
    out, cur = [], ""
    for p in parts:
        words = p.split()
        for w in words:
            cand = (cur + " " + w).strip()
            if len(cand) > MAXC and cur:
                out.append(cur); cur = w
            else:
                cur = cand
        if len(cur) > MAXC * 0.55:  # close a chunk at a clause end once it is reasonably full
            out.append(cur); cur = ""
    if cur:
        out.append(cur)
    return out

def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

data = json.load(open(sys.argv[1]))
line = next(l for l in data["lines"] if l["id"] == sys.argv[2])
dur, delay = float(sys.argv[3]), float(sys.argv[4])
cs = chunks(line["text"])
total = sum(len(c) for c in cs)
head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H66000000,0,0,0,0,100,100,0,0,4,10,0,2,60,60,22,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
t = delay
ev = []
for c in cs:
    d = dur * len(c) / total
    ev.append(f"Dialogue: 0,{ts(t)},{ts(t + d)},Sub,,0,0,0,,{c}")
    t += d
open(sys.argv[5], "w").write(head + "\n".join(ev) + "\n")
print(len(cs), "chunks")
