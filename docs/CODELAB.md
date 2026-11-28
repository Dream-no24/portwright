# Codelab: Port a Linux C++ library to QNX OS 8.0 — no QNX hardware, no Linux PC

**You will:** install QNX SDP 8.0 headlessly in a cloud Linux box, boot QNX 8.0 in QEMU, port a real library
(spdlog) and run its tests on QNX. Then you will see *why* each change was needed.
**Time:** about 30 minutes; verified end to end on a fresh 2-core codespace on 2026-11-29 (SDP install 7 min incl. one license-key activation, QEMU image 32 s, hello on QNX 47 s, spdlog autoport + run 10 min). **Cost:** free (QNX Everywhere non-commercial license,
GitHub Codespaces free hours). Works from any laptop with a browser, including Apple Silicon Macs, which the SDP host
tools do not support natively.

## 1. Get a QNX license (5 min)
1. Create a myQNX account at qnx.com and confirm the e-mail.
2. Open https://www.qnx.com/products/everywhere/, accept the terms, request the free non-commercial license.
3. When it appears in the myQNX License Manager: **Accept License**, then **Deploy** it to your own e-mail.

## 2. A Linux x86_64 machine in the browser (3 min)
Open the portwright repository in GitHub Codespaces (2-core machine). The dev container is Ubuntu 24.04 x86_64 with
QEMU preinstalled. Check: `uname -m` → `x86_64`, `qemu-system-x86_64 --version`.
> Tip: stop the codespace when you are done; the SDP stays installed for next time.

## 3. Install QNX SDP 8.0 without a GUI (10 min)
```bash
QNX_USER=you@example.com bash scripts/setup-sdp.sh      # asks for your myQNX password, never stores it
```
The script logs in to download QNX Software Center for Linux, then runs `qnxsoftwarecenter_clt -installBaseline com.qnx.qnx800`.
If it stops with *License key is not activated*, run the command it suggests with `-activateLicenseKey <key>` and rerun.
Check: `source ~/qnx800/qnxsdp-env.sh && qcc -V` lists `gcc_ntox86_64`.

## 4. Hello, QNX (5 min)
```bash
printf '#include <stdio.h>\n#include <sys/neutrino.h>\nint main(void){printf("Hello from QNX 8.0! chid=%%d\\n", ChannelCreate(0));return 0;}\n' > hello.c
qcc -Vgcc_ntox86_64 -o hello hello.c
bash scripts/make-vm.sh                                  # mkqnximage: QEMU image with a 2 GB data partition
python3 scripts/qemu-run.py --image ~/vm/output/disk-qemu --serve . --log hello.log \
  "sleep 20; cd /tmp && curl -s --retry 10 --retry-connrefused -O http://10.0.2.2:8000/hello && chmod +x hello && ./hello"
grep Hello hello.log
```
Things that surprised us, so they won't surprise you:
- Codespaces has no KVM, so `qemu-run.py` starts QEMU in software emulation with `-cpu max`.
- `mkqnximage --run` wants bridge networking; `qemu-run.py` uses user-mode networking instead (host = 10.0.2.2).
- Files travel by `curl` from a small HTTP server on the host, so no SSH setup is needed.
- `/tmp` on the generated image points into `/data/var/tmp`; paths printed by programs may show the long form.

## 5. Port spdlog automatically (10 min)
```bash
bash scripts/autoport.sh spdlog https://github.com/gabime/spdlog.git v1.x \
     "-DSPDLOG_BUILD_TESTS=ON -DSPDLOG_BUILD_EXAMPLE=ON" "tests/spdlog-utests example/example"
cat logs/auto-spdlog/AUTOPORT_REPORT.md
```
What happens: build 1 fails with 24 errors such as `'setenv' was not declared` and `'::close' has not been declared`. portwright matches them to
rule `qnx-feature-test-macros`: with a strict `-std=c++NN`, QNX headers hide POSIX/BSD declarations unless `_QNX_SOURCE`
is defined. It adds, guarded for QNX only:
```cmake
if(CMAKE_SYSTEM_NAME STREQUAL "QNX")
  add_compile_definitions(_QNX_SOURCE)
  list(APPEND CMAKE_REQUIRED_DEFINITIONS -D_QNX_SOURCE)
endif()
```
Build 2 fails with link errors such as `undefined reference to 'socket'` and `'connect'` → rule `qnx-missing-lsocket`: QNX keeps the BSD socket
API in `libsocket`, so it adds `link_libraries(socket)` for QNX. Build 3 succeeds, then the example and the tests run on QNX.

## 6. Port by hand: the same ideas, applied yourself
The rule file `rules/qnx80.yaml` is a checklist of the differences we met. The five that mattered most:

| Symptom on QNX 8.0 | Why | Fix |
|---|---|---|
| `#error "Unexpected platform"` | code whitelists `__linux__` | add a `__QNX__` branch (QNX is ELF + POSIX) |
| `'_Unwind_Backtrace' was not declared` | QNX `<unwind.h>` hides it without `_GNU_SOURCE` | define `_GNU_SOURCE` before including it |
| `link.h` / `elf.h` not found | QNX ships `<sys/link.h>`, `<sys/elf.h>` | conditional includes |
| `readlink("/proc/self/exe")` fails at run time | QNX has `/proc/self/exefile` (a text file) | read the file instead |
| `/proc/self/maps` missing | QNX has `/proc/self/pmap` (CSV with a header) | parse the CSV |

## 7. Clean up
`exit` the QEMU runs (they are started with `-snapshot`, so the image stays clean) and stop the codespace.
