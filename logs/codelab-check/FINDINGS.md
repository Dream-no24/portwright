# Codelab check on a fresh codespace (2026-11-29)

Followed docs/CODELAB.md steps 2-5 with scripts/codelab-check.sh on a brand-new 2-core codespace.

| Step | Time | Result |
|---|---|---|
| SDP install (first try) | 61 s | stops: "License key is not activated" (expected on a fresh machine; codelab tells the reader what to do) |
| activate key + install again | 5 s + 344 s | OK, ~/qnx800 = 3.6 GB, qcc lists gcc_ntox86_64 |
| hello build | <1 s | OK |
| QEMU image (make-vm) | failed twice, then 32 s | two script bugs found and fixed (below) |
| hello on QNX 8.0 | 47 s | "Hello from QNX 8.0! chid=1" |
| spdlog autoport + example on QNX | 576 s | build OK (same 3 iterations), example exit 0 |

Bugs found only by starting from scratch (fixed in the repo):
1. Scripts used `set -u`; in a fresh shell `qnxsdp-env.sh` touches unset variables, so `make-vm.sh` exited at once.
2. `make-vm.sh` wrote its log into `~/vm` before calling mkqnximage, which refuses a non-empty directory that is not an image directory.
