import sys, re, os
from PIL import Image, ImageDraw, ImageFont
ass, outd = sys.argv[1], sys.argv[2]; os.makedirs(outd, exist_ok=True)
F = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 44)
def sec(t): h, m, s = t.split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
n = 0
for l in open(ass, encoding="utf8"):
    if not l.startswith("Dialogue:"): continue
    p = l.strip().split(",", 9); s, e, text = sec(p[1]), sec(p[2]), re.sub(r"\{[^}]*\}", "", p[9]).replace("\\N", " ")
    words = text.split(); lines = []; cur = ""
    for w in words:
        t = (cur + " " + w).strip()
        if F.getlength(t) <= 1640: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur)
    im = Image.new("RGBA", (1920, 144), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    y = 72 - (len(lines) * 54) // 2
    for ln in lines:
        w = F.getlength(ln); d.text(((1920 - w) / 2, y), ln, font=F, fill=(242, 242, 242, 255), stroke_width=2, stroke_fill=(20, 20, 20, 255)); y += 54
    p_ = os.path.join(outd, f"{n:03d}.png"); im.save(p_); print(f"{s:.2f} {e:.2f} {p_}"); n += 1
