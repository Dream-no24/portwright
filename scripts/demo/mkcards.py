"""Draw the two full-screen cards of the demo video (results table, one-command card) at 1920x936 (1080p minus subtitle band).
Usage: python3 mkcards.py <out-dir>"""
import sys, os
from PIL import Image, ImageDraw, ImageFont
W, H = 1920, 936
ARIAL = "/System/Library/Fonts/Supplemental/Arial.ttf"; ARIALB = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
f = lambda sz, b=False: ImageFont.truetype(ARIALB if b else ARIAL, sz)
ink, mut, ok, part, line = (22, 32, 42), (85, 98, 112), (26, 127, 55), (154, 103, 0), (216, 222, 228)
out = sys.argv[1]; os.makedirs(out, exist_ok=True)

im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
d.text((96, 44), "10 libraries, zero human edits, all build for QNX 8.0", font=f(54, True), fill=ink)
d.text((96, 118), "Each library's own tests, run on QNX 8.0 in QEMU", font=f(32), fill=mut)
rows = [("cpptrace", "155 / 155", "all pass"), ("zlib-ng", "2 / 2", "all pass"), ("Mbed TLS", "selftest", "all pass"),
        ("yaml-cpp", "1007 / 1008", "most pass"), ("fmt", "567 / 569", "most pass"),
        ("spdlog", "216 / 216 one by one; full run crashes", "one by one"),
        ("libzmq", "106 pass, 9 skip, 3 fail", "most pass"), ("libuv", "434 / 472", "most pass"),
        ("cJSON", "18 / 20 programs", "most pass"), ("Paho MQTT C", "builds; tests need a broker", "build only")]
y = 180
for n, t, v in rows:
    d.line((96, y, W - 96, y), fill=line, width=1)
    d.text((96, y + 14), n, font=f(38, True), fill=ink); d.text((470, y + 14), t, font=f(38), fill=ink)
    c = ok if v == "all pass" else (part if v in ("most pass", "one by one") else mut)
    d.text((1500, y + 14), v, font=f(38, True), fill=c); y += 69
d.line((96, y, W - 96, y), fill=line, width=1)
d.text((96, y + 18), "Upstream pull requests: cpptrace #340, libzmq #4956", font=f(32), fill=mut)
im.save(os.path.join(out, "results.png"))

W2 = 1920
im = Image.new("RGB", (W, H), (28, 30, 33)); d = ImageDraw.Draw(im)
mono = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 46)
d.text((110, 120), "The whole input: a repository URL and one command", font=f(38), fill=(160, 170, 180))
lines = ["$ bash scripts/autoport.sh spdlog \\", "    https://github.com/gabime/spdlog.git v1.x \\",
         '    "-DSPDLOG_BUILD_TESTS=ON -DSPDLOG_BUILD_EXAMPLE=ON" \\', '    "tests/spdlog-utests example/example"']
y = 250
for i, l in enumerate(lines):
    d.text((110, y), l, font=mono, fill=(166, 226, 46) if i == 0 else (235, 235, 235)); y += 84
d.text((110, 680), "Output: a reviewable patch, an HTML port record,", font=f(38), fill=(160, 170, 180))
d.text((110, 735), "and the library's own test results on QNX 8.0", font=f(38), fill=(160, 170, 180))
im.save(os.path.join(out, "command.png"))
print("cards ok")
