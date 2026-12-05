"""v7 scenes: large type, only the key lines, lines appear as they would on a real terminal (no long still frames).
Usage: python3 render_scenes3.py OUTDIR  (writes s2c s2 s3 s5 s6 s7 s8r .mp4 with the durations in DUR)"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
W, H = 1920, 936; PANEL = (110, 24, 1810, 912)
BG, PBG, FG = (17, 17, 17), (39, 40, 34), (248, 248, 242)
GREEN, CYAN, RED, AMB = (166, 226, 46), (102, 217, 239), (249, 38, 114), (253, 151, 31)
FSZ = {"s2c": 46, "s2": 54, "s3": 56, "s5": 60, "s6": 48, "s7": 54}
def setfont(fs_):
    global FS, LH, REG, BOLD, ADV, COLS, ROWS
    FS = fs_; LH = int(fs_ * 1.3)
    REG = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FS, index=0); BOLD = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FS, index=1)
    ADV = REG.getlength("M"); COLS = int((PANEL[2] - PANEL[0] - 56) // ADV); ROWS = int((PANEL[3] - PANEL[1] - 40) // LH)
setfont(42)
DUR = {"s2c": 17.5, "s2": 15.0, "s3": 16.5, "s5": 8.0, "s6": 18.5, "s7": 8.0, "s8r": 18.0}
def fit(t): return t if len(t) <= COLS else t[:COLS - 1] + "…"
def frame(lines, cursor=True):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); d.rounded_rectangle(PANEL, radius=10, fill=PBG)
    vis = lines[-ROWS:]; y = PANEL[1] + 22
    for t, c, b in vis: d.text((PANEL[0] + 28, y), fit(t), font=BOLD if b else REG, fill=c); y += LH
    if cursor: d.rectangle((PANEL[0] + 28, y + 6, PANEL[0] + 28 + ADV * 0.9, y + LH - 8), fill=FG)
    return im
def encode(states, name, T):
    lst = os.path.join(OUT, name + ".txt")
    with open(lst, "w") as f:
        for i, (im, t) in enumerate(states):
            p = os.path.join(OUT, f"{name}_{i:03d}.png"); im.save(p); f.write(f"file '{p}'\nduration {t:.3f}\n")
        f.write(f"file '{p}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=30,tpad=stop_mode=clone:stop_duration=30,format=yuv420p", "-t", f"{T:.3f}", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", os.path.join(OUT, name + ".mp4")], check=True)
def terminal(name, script, T):
    """script: list of (kind, text, color). kind 'cmd' types the command, 'out' prints a line, 'gap' pauses."""
    n_cmd = sum(1 for k, *_ in script if k == "cmd"); n_out = sum(1 for k, *_ in script if k == "out")
    hold = 1.0; cmd_t = 0.7; step = max(0.18, min(1.4, (T - hold - 0.5 - n_cmd * cmd_t) / max(1, n_out)))
    lines, states = [], []
    def push(t): states.append((frame(lines), t))
    push(0.06)
    for k, text, color in script:
        if k == "cmd":
            s = "$ " + text; shown = ""
            parts = [s[:i] for i in range(10, len(s) + 1, 6)] + [s]
            lines.append(("", FG, False))
            for p in parts:
                lines[-1] = (p, GREEN, True); push(cmd_t / len(parts))
        elif k == "out": lines.append((text, color or FG, False)); push(step)
        elif k == "head": lines.append((text, CYAN, True)); push(step)
    push(hold)
    encode(states, name, T)
S = {}
S["s2c"] = [("cmd", "bash scripts/quickstart.sh", 0), ("out", "[1/3] downloading QNX Software Center", 0), ("out", "[2/3] installing QNX SDP 8.0 baseline", 0), ("out", "[2b] licence not active on this machine: activating", AMB), ("out", "[3/3] done", 0),
 ("head", "portwright autoport report", 0), ("out", "iter 1 | build rc 1 | 15 errors | 3 rules | 7 edits", 0), ("out", "iter 2 | build rc 1 |  2 errors | 2 rules | 4 edits", 0), ("out", "iter 3 | build rc 0 |  0 errors", GREEN),
 ("out", "patch: 9 files changed, +104 -5", 0), ("out", "[==========] 155 tests from 24 test suites ran.", 0), ("out", "[  PASSED  ] 155 tests.", GREEN), ("out", "QUICKSTART_RC=0", GREEN)]
S["s2"] = [("cmd", "cmake --build build   # cpptrace, unmodified", 0), ("out", "platform.hpp:18:3: error: #error \"Unexpected platform\"", RED), ("out", "                                       (37 times)", AMB),
 ("out", "unwind_with_unwind.cpp:59: '_Unwind_Backtrace'", RED), ("out", "                      was not declared in this scope", RED), ("out", "dwarf_resolver.cpp:155: 'CPPTRACE_MAX_PATH'", RED), ("out", "                      was not declared in this scope", RED),
 ("out", "ninja: build stopped: cannot make progress", AMB), ("cmd", "... | grep -c 'error:'", 0), ("out", "50", RED)]
S["s3"] = [("cmd", "bash scripts/autoport.sh cpptrace", 0), ("head", "iteration 1: 15 errors", 0), ("out", "  qnx-unexpected-platform", GREEN), ("out", "  qnx-unwind-gnu-source", GREEN), ("out", "  qnx-libcxx-abi-namespace", GREEN),
 ("head", "iteration 2: 2 errors", 0), ("out", "  qnx-link-h-location", GREEN), ("out", "  qnx-elf-h-location", GREEN), ("head", "iteration 3: 0 errors", 0), ("out", "final build rc: 0", GREEN), ("out", "patch: 9 files, +104 -5, no human edits", 0)]
S["s5"] = [("head", "cpptrace: hand-written vs portwright", 0), ("out", "                 by hand      portwright", 0), ("out", "build runs       4 manual     3 automatic", 0), ("out", "files / lines   14, +95 -22   9, +104 -5", 0), ("out", "tests on QNX    154 / 155    155 / 155", GREEN)]
S["s6"] = [("head", "libzmq: no rule fits", 0), ("out", "iter 1 | build rc 1 | 134 errors | rules: none", AMB), ("out", "iter 2 | build rc 1 |   1 error  | model fix", 0), ("out", "iter 3 | build rc 0 |   0 errors", GREEN),
 ("head", "model fix is kept only if the QNX build improves", 0), ("out", "gemini-3.6-flash   accepted = True", GREEN), ("out", "groq gpt-oss-120b   accepted = True", GREEN),
 ("cmd", "git diff CMakeLists.txt", 0), ("out", "+if(CMAKE_SYSTEM_NAME STREQUAL \"QNX\")", GREEN), ("out", "+  add_definitions(-D_QNX_SOURCE)", GREEN), ("out", "+endif()", GREEN), ("out", "patch: 2 files, +6", 0)]
S["s7"] = [("head", "spdlog: third library, no new rules", 0), ("out", "iter 1 | 24 errors | feature-test-macros, libcxx-abi", AMB), ("out", "iter 2 | 11 errors | missing-lsocket", AMB), ("out", "iter 3 |  0 errors", GREEN),
 ("out", "+ link_libraries(socket)", GREEN), ("out", "+ add_compile_definitions(_QNX_SOURCE)", GREEN), ("out", "patch: 1 file, +9", 0)]
for k, T in DUR.items():
    if k in S:
        mx = max(len(t) for _, t, _ in S[k]); n = len(S[k]) + 1
        fs_ = int(min(76, 1640 / (0.602 * mx), 840 / (1.3 * n)))
        setfont(max(36, fs_)); terminal(k, S[k], T)
# results table, rows appear one by one
ROWS_T = [("cpptrace", "155 / 155", "all pass"), ("zlib-ng", "2 / 2", "all pass"), ("Mbed TLS", "selftest", "all pass"), ("yaml-cpp", "1007 / 1008", "most pass"), ("fmt", "567 / 569", "most pass"),
 ("spdlog", "216 / 216 one by one", "most pass"), ("libzmq", "106 pass, 9 skip, 3 fail", "most pass"), ("libuv", "434 / 472", "most pass"), ("cJSON", "18 / 20 programs", "most pass"), ("Paho MQTT C", "builds; needs a broker", "build only")]
TF = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44); TB = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 54, index=1); SM = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 36)
def table(k):
    im = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(im)
    d.text((110, 34), "10 libraries, zero human edits, all build for QNX 8.0", font=TB, fill=(20, 20, 20)); d.text((110, 104), "each library's own tests, run in QEMU on QNX 8.0", font=SM, fill=(110, 110, 110))
    y = 190
    for i, (a, b, c) in enumerate(ROWS_T[:k]):
        col = (31, 140, 76) if c == "all pass" else ((150, 90, 0) if c == "most pass" else (90, 90, 90))
        if i == k - 1: d.rectangle((90, y - 6, 1830, y + 62), fill=(236, 244, 255))
        d.text((120, y), a, font=TF, fill=(20, 20, 20)); d.text((560, y), b, font=TF, fill=(40, 40, 40)); d.text((1500, y), c, font=TF, fill=col); y += 72
    return im
states = [(table(0), 0.6)]
per = (DUR["s8r"] - 0.6 - 3.0) / len(ROWS_T)
for k in range(1, len(ROWS_T) + 1): states.append((table(k), per if k < len(ROWS_T) else 3.0))
encode(states, "s8r", DUR["s8r"])
print("ok", {k: DUR[k] for k in DUR}, "cols", COLS, "rows", ROWS)
