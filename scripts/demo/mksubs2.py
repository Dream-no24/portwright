"""Word-timed subtitles: script text verbatim (numbers in written form), cut into short chunks of 7-10 words that
appear when the first word is spoken and disappear after the last one.
Word times come from a speech recogniser run on the narration (JSON list of {w, s, e}); recogniser words are only
used for timing and are aligned to the script with difflib, so its spelling mistakes never reach the screen.
Usage: python3 mksubs2.py script.json <line-id> words.json <onset-seconds> <delay-seconds> out.ass"""
import difflib, json, math, os, re, struct, subprocess, sys

SPOKEN = [  # spoken form in the script -> written form on screen
    ("one hundred fifty-five of one hundred fifty-five", "155 of 155"),
    ("eight point oh", "8.0"), ("four point four", "4.4"), ("Fifty", "50"), ("fourteen", "14"), ("nine", "9"),
    ("three iterations", "3 iterations"), ("Three iterations", "Three iterations"),
]

def tokens(text):
    out = []  # (display, number of spoken words)
    rest = text
    pat = "|".join(re.escape(a) for a, _ in SPOKEN)
    for m in re.finditer(r"(" + pat + r")([.,;:!?]?)|(\S+)", rest):
        if m.group(1):
            disp = dict(SPOKEN)[m.group(1)] + (m.group(2) or "")
            out.append((disp, len(m.group(1).split())))
        else:
            out.append((m.group(3), 1))
    return out

def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())

FUNCTION = {"a","an","the","and","or","but","no","of","to","in","on","at","for","with","by","its","is","are","it","that","each","every","only","if"}

def chunks(toks, lo=7, hi=10):
    res, cur, n = [], [], 0
    for i, t in enumerate(toks):
        cur.append(i); n += 1
        end_clause = re.search(r"[.,;:!?]$", t[0]) is not None
        weak = re.sub(r"[^a-z]", "", t[0].lower()) in FUNCTION
        if n >= hi and any(re.search(r"[.!?]$", x[0]) for x in toks[i + 1:i + 3]) and n < hi + 2:
            continue  # sentence ends within two words: keep it together
        if (n >= hi and not weak) or n >= hi + 2 or (n >= lo and end_clause) or (re.search(r"[.!?]$", t[0]) and n >= 3):
            res.append(cur); cur, n = [], 0
    if cur:
        if res and len(cur) < 3: res[-1] += cur
        else: res.append(cur)
    return res

def ts(t):
    t = max(0.0, t); return f"0:{int(t // 60):02d}:{t % 60:05.2f}"

script, lid, words, onset, delay, out = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), sys.argv[6]
AUDIO = sys.argv[7] if len(sys.argv) > 7 else None

def speech_onsets(path, ffmpeg=os.environ.get("FFMPEG", "ffmpeg")):
    """Times (s) where speech starts after a pause, from a 10 ms RMS envelope of the narration audio itself."""
    raw = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    n = len(raw) // 2
    smp = struct.unpack("<%dh" % n, raw[: 2 * n])
    fr = 160
    db = [20 * math.log10(max(1.0, math.sqrt(sum(x * x for x in smp[i:i + fr]) / fr))) for i in range(0, n - fr, fr)]
    thr = max(db) - 32
    on, quiet = [], 99
    for i, v in enumerate(db):
        if v > thr:
            if quiet >= 5: on.append(i * 0.01)
            quiet = 0
        else:
            quiet += 1
    return on
text = next(l["text"] for l in json.load(open(script))["lines"] if l["id"] == lid)
toks = tokens(text)
spoken = [w for t in toks for w in ([t[0]] if t[1] == 1 else ["#"] * t[1])]
spoken_full = text.split()
rec = json.load(open(words))
a = [norm(w) for w in spoken_full]; b = [norm(r["w"]) for r in rec]
start, end = [None] * len(a), [None] * len(a)
for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
    for k in range(blk.size):
        start[blk.a + k] = rec[blk.b + k]["s"]; end[blk.a + k] = rec[blk.b + k]["e"]
total_end = rec[-1]["e"] if rec else 1.0
start[0] = max(onset, start[0] if start[0] is not None else onset) if start[0] is None or start[0] < onset else start[0]
if end[-1] is None: end[-1] = total_end
for i in range(len(a)):  # fill gaps by linear interpolation
    if start[i] is None:
        j = next((k for k in range(i + 1, len(a)) if start[k] is not None), None)
        prev = end[i - 1] if i and end[i - 1] is not None else start[0]
        nxt = start[j] if j is not None else total_end
        span = (j if j is not None else len(a)) - i + 1
        start[i] = prev + (nxt - prev) / span
    if end[i] is None:
        end[i] = start[i + 1] if i + 1 < len(a) and start[i + 1] is not None else start[i] + 0.3
if AUDIO:
    ons = speech_onsets(AUDIO)
    def snap(t, lim=0.45, e=None):
        c = [o for o in ons if abs(o - t) <= lim or (e is not None and t <= o <= e)]
        if not c: return t
        if e is not None and e - t > 0.5:  # a short word stretched over a pause: speech really starts after the pause
            late = [o for o in c if o >= t and o <= e]
            if late: return max(late)
        return min(c, key=lambda o: abs(o - t))
else:
    snap = lambda t, lim=0.45, e=None: t
# map token index -> spoken word index range
idx, rng = 0, []
for t in toks:
    rng.append((idx, idx + t[1] - 1)); idx += t[1]
import os
SUBFONT = os.environ.get("SUBFONT", "DejaVu Sans")
head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,__FONT__,28,&H00F2F2F2,&H00F2F2F2,&H00202020,&H80000000,0,0,0,0,100,100,0,0,1,1,1,2,80,80,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".replace("__FONT__", SUBFONT)
ev, report = [], []
cs = chunks(toks)
for ci, c in enumerate(cs):
    s = snap(start[rng[c[0]][0]], 0.9 if ci == 0 else 0.45, end[rng[c[0]][0]]); e = end[rng[c[-1]][1]] + 0.25
    if ci + 1 < len(cs): e = min(e, snap(start[rng[cs[ci + 1][0]][0]], 0.45, end[rng[cs[ci + 1][0]][0]]) - 0.02)
    txt = " ".join(toks[i][0] for i in c)
    ev.append(f"Dialogue: 0,{ts(s + delay)},{ts(e + delay)},Sub,,0,0,0,,{txt}")
    report.append((round(s + delay, 2), txt))
open(out, "w").write(head + "\n".join(ev) + "\n")
print(json.dumps(report))
