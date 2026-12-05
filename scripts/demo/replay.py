"""Replay a recorded QEMU console timeline ([seconds, text] per line) as a real terminal video.
Waits longer than MAXGAP are shortened (cut, not sped up); typed/printed output keeps its real order and relative timing."""
import json, sys, hashlib, os, subprocess
import pyte
from PIL import Image, ImageDraw, ImageFont
tl_path, outdir, total = sys.argv[1], sys.argv[2], float(sys.argv[3])
MAXGAP = float(sys.argv[4]) if len(sys.argv) > 4 else 0.35
COLS, ROWS = 80, 40
SHOW_COLS, SHOW_ROWS = 62, 15
W, H = 1920, 936
FS = 44
REG = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FS, index=0)
BOLD = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FS, index=1)
ADV = REG.getlength("M"); LH = int(FS * 1.2)
os.makedirs(outdir, exist_ok=True)
ev = [json.loads(l) for l in open(tl_path) if l.strip()]
# compress time
t_new, last, comp = [], None, 0.0
for t, d in ev:
    if last is not None: comp += min(t - last, MAXGAP)
    last = t; t_new.append(comp)
dur = comp + 1.5
scale = total / dur if dur > total else 1.0
screen = pyte.Screen(COLS, ROWS); stream = pyte.Stream(screen)
def render():
    im = Image.new("RGB", (W, H), (17, 17, 17)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((110, 24, 1810, 912), radius=10, fill=(39, 40, 34))
    # last non-empty rows
    import re
    raw = ["".join(screen.buffer[i][c].data for c in range(COLS)).rstrip() for i in range(ROWS)]
    clean = []; skip = False
    for ln in raw:
        ln = re.sub(r'\s*\(\d+ ms( total)?\)', '', ln)
        if skip:
            if 'rc=$?' in ln: skip = False
            continue
        if ln.startswith('sleep 20;'):
            skip = 'rc=$?' not in ln; continue
        if 'PW_DONE' in ln and not ln.startswith('#'): continue
        if ln.startswith('# '):
            ln = ln.split('; ech')[0].split('; echo')[0]
        if re.fullmatch(r'\d+__ rc=\$\?', ln.strip()) or ln.strip() in ('_""0__ rc=$?',): continue
        clean.append(ln)
    rows = [(i, s) for i, s in enumerate(clean)]
    ROWS_N = len(rows)
    nz = [i for i, s in rows if s.strip()]
    end = (max(nz) + 1) if nz else 1
    start = max(0, end - SHOW_ROWS)
    y = 24 + 22
    for i in range(start, end):
        line = rows[i][1][:SHOW_COLS]
        col = (166, 226, 46) if line.startswith(("#", "$")) else (248, 248, 242)
        d.text((110 + 30, y), line, font=REG, fill=col); y += LH
    return im
fps = 15; n = int(total * fps); idx = 0; states = []; prev = None; hold = 0
for k in range(n):
    tv = k / fps / scale
    while idx < len(ev) and t_new[idx] <= tv:
        import re as _re; stream.feed(_re.sub(r'\s*\(\d+ ms( total)?\)', '', ev[idx][1])); idx += 1
    im = render(); h = hashlib.md5(im.tobytes()).hexdigest()
    if h != prev:
        p = os.path.join(outdir, f"f{len(states):05d}.png"); im.save(p); states.append([p, 1 / fps]); prev = h
    else: states[-1][1] += 1 / fps
with open(os.path.join(outdir, "list.txt"), "w") as f:
    for p, t in states: f.write(f"file '{p}'\nduration {t:.3f}\n")
    f.write(f"file '{states[-1][0]}'\n")
print(len(states), "frames; compressed duration", round(dur, 1), "s ->", total, "s")
