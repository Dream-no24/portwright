"""Re-render the terminal scenes of the demo video at 1920x1080-ready size (scene area 1920x936).

Every scene replays the same commands as scripts/demo/sN.sh: the title, each command echoed in green, its output,
then a hold. Outputs of s3 and s5-s8 are produced by running the same shell commands on the repository files here;
outputs of s2 (unmodified cpptrace build errors) and s4 (QNX 8.0 test run in QEMU) were recorded earlier on the
QNX build host and are replayed from the saved transcripts in scripts/demo/transcripts/.

Usage: python3 render_scenes.py <out-dir> <scene:seconds> ...      e.g. s3:12.4 s4:9
"""
import os, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
W, H = 1920, 936
PANEL = (110, 24, 1810, 912)
FONT_SIZE = 31
LINE_H = 37
BG, PANEL_BG, FG = (17, 17, 17), (39, 40, 34), (248, 248, 242)
GREEN, CYAN = (166, 226, 46), (102, 217, 239)
REG = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FONT_SIZE, index=0)
BOLD = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", FONT_SIZE, index=1)
ADV = REG.getlength("M")
COLS = int((PANEL[2] - PANEL[0] - 48) // ADV)
ROWS = int((PANEL[3] - PANEL[1] - 36) // LINE_H)


def wrap(text):
    out = []
    for part in text.split("\n"):
        out += textwrap.wrap(part, COLS, drop_whitespace=False, replace_whitespace=False, break_long_words=True) or [""]
    return out


def draw(lines, cursor=True):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(PANEL, radius=10, fill=PANEL_BG)
    vis = lines[-ROWS:]
    y = PANEL[1] + 20
    for text, color, bold in vis:
        d.text((PANEL[0] + 24, y), text, font=BOLD if bold else REG, fill=color)
        y += LINE_H
    if cursor:
        d.rectangle((PANEL[0] + 24, y + 4, PANEL[0] + 24 + ADV, y + LINE_H - 4), fill=FG)
    return im


def sh(cmd):
    r = subprocess.run(["bash", "-c", cmd], cwd=REPO, capture_output=True, text=True)
    return r.stdout.rstrip("\n")


def transcript(name):
    return open(os.path.join(HERE, "transcripts", name)).read().rstrip("\n")


# (title, [(echoed command, output text)])
SCENES = {
    "s2": ("An unmodified library on QNX 8.0: cpptrace", [
        (transcript("s2_cmd1.txt"), transcript("s2_out1.txt")),
        ("cmake --build build -- -k 0 2>&1 | grep -c 'error:'", "50")]),
    "s2c": ("One command on a fresh Ubuntu 24.04 machine (excerpt of the real run log)", [
        ("QNX_USER=<myQNX email> bash scripts/quickstart.sh",
         [transcript("s2c_chunk1.txt"), transcript("s2c_chunk2.txt"), transcript("s2c_chunk3.txt")])]),
    "s3": ("portwright autoport: rules first, every fix linked to QNX docs", [
        ("bash scripts/autoport.sh cpptrace-demo <cpptrace@91b6b78> ...", transcript("s3_out1.txt")),
        ("sed -n '5,20p' logs/auto-cpptrace/AUTOPORT_REPORT.md | cut -c1-86",
         sh("sed -n '5,20p' logs/auto-cpptrace/AUTOPORT_REPORT.md | cut -c1-86"))]),
    "s4": ("Boot QNX 8.0 in QEMU and run cpptrace's own tests", [
        (transcript("s4_cmd1.txt"), transcript("s4_out1.txt"))]),
    "s5": ("Hand-written port vs portwright autoport (cpptrace)", [
        ("sed -n '/^| |/,/^$/p' /workspaces/portwright/docs/CPPTRACE_HUMAN_VS_AUTO.md | cut -c1-108",
         sh("sed -n '/^| |/,/^$/p' docs/CPPTRACE_HUMAN_VS_AUTO.md | cut -c1-108"))]),
    "s6": ("No rule fits? Ask any model - keep the fix only if the QNX build improves", [
        ("cd /workspaces/portwright && sed -n '1,12p' logs/auto-libzmq-llm2/AUTOPORT_REPORT.md",
         sh("sed -n '1,12p' logs/auto-libzmq-llm2/AUTOPORT_REPORT.md")),
        ("grep -A2 'LLM fallback' -m1 logs/auto-libzmq-llm2/AUTOPORT_REPORT.md; grep -E '^- model' logs/auto-libzmq-llm2/AUTOPORT_REPORT.md | cut -c1-150",
         sh("grep -A2 'LLM fallback' -m1 logs/auto-libzmq-llm2/AUTOPORT_REPORT.md; grep -E '^- model' logs/auto-libzmq-llm2/AUTOPORT_REPORT.md | cut -c1-150")),
        ("cat logs/auto-libzmq-llm2/0001-portwright-auto.patch | head -24",
         sh("cat logs/auto-libzmq-llm2/0001-portwright-auto.patch | head -24"))]),
    "s7": ("Third library, no new rules, no human edits: spdlog", [
        ("cd /workspaces/portwright && sed -n '1,12p' logs/auto-spdlog/AUTOPORT_REPORT.md",
         sh("sed -n '1,12p' logs/auto-spdlog/AUTOPORT_REPORT.md")),
        ("cat targets/ports/spdlog/patches/auto-0001-portwright.patch",
         sh("cat targets/ports/spdlog/patches/auto-0001-portwright.patch"))]),
}


def build(scene, total, outdir):
    title, runs = SCENES[scene]
    lines, states = [], []  # states: (image, seconds)
    def push(t):
        states.append((draw(lines), t))
    lines.append(("", FG, False)); push(0.4)
    for l in wrap(f"== {title} =="):
        lines.append((l, CYAN, True))
    lines.append(("", FG, False)); push(1.5)
    fixed = 1.9 + 0.8 * len(runs)
    hold = max(1.0, (total - fixed) / len(runs))
    for cmd, out in runs:
        for l in wrap("$ " + cmd):
            lines.append((l, GREEN, True))
        push(0.8)
        chunks = out if isinstance(out, list) else [out]
        for ci, ch in enumerate(chunks):
            for l in wrap(ch):
                lines.append((l, FG, False))
            lines.append(("", FG, False))
            push(hold / len(chunks) * (1.4 if ci == len(chunks) - 1 else 0.8))
    lst = os.path.join(outdir, f"{scene}.txt")
    with open(lst, "w") as f:
        for i, (im, t) in enumerate(states):
            p = os.path.join(outdir, f"{scene}_{i}.png"); im.save(p)
            f.write(f"file '{p}'\nduration {t:.3f}\n")
    out = os.path.join(outdir, f"{scene}.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=30,tpad=stop_mode=clone:stop_duration=30,format=yuv420p", "-t", f"{total:.3f}",
                    "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-tune", "stillimage", out], check=True)
    return out


if __name__ == "__main__":
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    for a in sys.argv[2:]:
        s, t = a.split(":")
        print(build(s, float(t), outdir))
