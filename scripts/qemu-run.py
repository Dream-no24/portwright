#!/usr/bin/env python3
"""Boot the mkqnximage QEMU image headless, run commands on the QNX serial console, capture output.
Files are served from --serve DIR over http (host 10.0.2.2:8000) and fetched with curl inside QNX,
because the default image's sshd crashes under TCG. Usage:
  python3 scripts/qemu-run.py --image ~/vm/output/disk-qemu --serve DIR --log logs/x.log "cmd1" "cmd2" ...
"""
import argparse, os, subprocess, sys, time, select, http.server, threading, functools

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--image', required=True); ap.add_argument('--serve', required=True)
    ap.add_argument('--log', required=True); ap.add_argument('--timeout', type=int, default=1800); ap.add_argument('--cmd-file', help='extra commands, one per line'); ap.add_argument('--per-cmd-timeout', type=int, default=0); ap.add_argument('cmds', nargs='*')
    a = ap.parse_args()
    if a.cmd_file:
        a.cmds += [l.strip() for l in open(a.cmd_file) if l.strip()]
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=a.serve)
    srv = http.server.ThreadingHTTPServer(('0.0.0.0', 8000), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
    q = subprocess.Popen(['qemu-system-x86_64', '-cpu', 'max', '-smp', '2', '-m', '2G', '-drive', f'file={a.image},format=raw,if=ide',
        '-snapshot', '-netdev', 'user,id=n0', '-device', 'virtio-net-pci,netdev=n0', '-nographic', '-monitor', 'none'],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
    out = open(a.log, 'wb'); buf = b''
    import json; tl = open(a.log + '.timeline', 'w'); t0 = time.time()  # real console timing, for replay videos
    def read_until(token, tmo):
        nonlocal buf; end = time.time() + tmo
        while time.time() < end:
            r, _, _ = select.select([q.stdout], [], [], 1)
            if r:
                d = os.read(q.stdout.fileno(), 65536)
                if not d: return False
                out.write(d); out.flush(); buf += d
                tl.write(json.dumps([round(time.time() - t0, 3), d.decode('latin1')]) + '\n'); tl.flush()
                if token in buf: buf = buf[buf.index(token) + len(token):]; return True
        return False
    ok = read_until(b'Startup complete', 300); time.sleep(3)
    if not ok: print('boot timeout'); q.kill(); sys.exit(2)
    for i, c in enumerate(a.cmds):
        mark = f'__PW_DONE_{i}__'.encode()
        # the typed text must not contain the marker itself, or the console echo would match it
        q.stdin.write((c + f'; echo __PW_DONE_""{i}__ rc=$?\n').encode()); q.stdin.flush()
        tmo = a.per_cmd_timeout if (a.per_cmd_timeout and i > 0) else a.timeout
        if not read_until(mark, tmo):
            out.write(f'\n[portwright] TIMEOUT cmd {i}\n'.encode()); out.flush()
            q.stdin.write(b'\x03\n'); q.stdin.flush()
            if q.poll() is not None: break
            continue
        read_until(b'\n', 5)
    q.kill(); srv.shutdown(); out.close(); print('log', a.log)

if __name__ == '__main__': main()
