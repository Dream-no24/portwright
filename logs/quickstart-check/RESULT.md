# quickstart.sh check on a fresh machine

- What ran: `bash scripts/quickstart.sh` (one command) on a brand-new GitHub Actions runner, Ubuntu 24.04 x86_64, 4 vCPU, no KVM,
  the same OS image family as the Codespace. It installed QNX SDP 8.0.0 with the owner's free license (including one license
  activation on the new machine, done automatically), built the QNX 8.0 QEMU image, ported cpptrace with no human edits
  and ran cpptrace's own tests on QNX 8.0.
- Result: **success, 155 / 155 of cpptrace's own tests pass on QNX 8.0; `quickstart.sh` took 265 s (about 4.4 minutes)**
  (about 5.3 minutes for the whole job including the runner setup and apt packages).
- Date: 2026-12-03. Run id 47073586940 (the run page is not linked because the SDP installer prints account-derived repository names).
- Not done: the same script was not timed inside a Codespace itself, because the Codespaces tunnel is blocked from the machine used
  for this check (browser terminal and `gh codespace ssh` both fail with a reset connection). A Codespace has 2 vCPUs, so expect
  it to be slower than this runner (the 2026-11-29 codelab run took about 18 minutes in a 2-core Codespace, see ../codelab-check/).

## Output (license keys and account names masked, timing values removed)
```
sudo apt-get install -y -qq --no-install-recommends qemu-system-x86 qemu-utils cmake ninja-build meson build-essential python3-venv python3-pip openssh-client sshpass
python3 -m venv ~/.venv-pw && ~/.venv-pw/bin/pip install -q -e .
(Reading database ... 216822 files and directories currently installed.)
[1/3] downloading QNX Software Center (Linux host, ~100 MB)
[2/3] installing QNX SDP 8.0 baseline into /home/runner/qnx800
Removing installation folder /home/runner/qnx800 with profile id null
[2b] license key is not activated on this machine: activating it (uses one activation of YOUR license)
Info: Initializing new installation folder /home/runner/qnx800 with profile id com.qnx.qnx800_1 [qnx.baseline=qnx800,qnx.debug=true,qnx.exp=false,qnx.dev=false,qnx.autopatch=true,qnx.licenseType=p0_tX
Info: Calling p2 director: -installIU com.qnx.qnx800/8.0.0.00141T202311271501L -tag InitialState -installIU com.qnx.qnx800/8.0.0.00141T202311271501L -repository file:/home/runner/.qnx/swupdate/server-
[3/3] done. Next: source /home/runner/qnx800/qnxsdp-env.sh && qcc -V
Done. Port record: logs/auto-cpptrace/AUTOPORT_REPORT.md and cpptrace-port-record.html
QUICKSTART_RC=0
QUICKSTART_SECONDS=265
# portwright autoport report
- final build rc: 0
- patch: 9 files changed, 104 insertions(+), 5 deletions(-)
| iter | build rc | errors | rules matched | edits |
| 1 | 1 | 15 | qnx-libcxx-abi-namespace, qnx-unexpected-platform, qnx-unwind-gnu-source | 7 |
| 2 | 1 | 2 | qnx-elf-h-location, qnx-link-h-location | 4 |
| 3 | 0 | 0 | - | 0 |
logs/auto-cpptrace/qemu-tests.log:# ./unittest 2>&1 | grep -E "PASSED|FAILED|tests from .* ran"; echo __PW_DONE_""1__ rc=$?
logs/auto-cpptrace/qemu-tests.log:[==========] 155 tests from 24 test suites ran.
logs/auto-cpptrace/qemu-tests.log:[  PASSED  ] 155 tests.
logs/auto-cpptrace/qemu-tests3.log:[----------] 29 tests from PruneSymbolTests
logs/auto-cpptrace/qemu-tests3.log:[==========] 155 tests from 24 test suites ran.
logs/auto-cpptrace/qemu-tests3.log:[  PASSED  ] 155 tests.
```
