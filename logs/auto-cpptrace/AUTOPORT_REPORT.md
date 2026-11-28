# portwright autoport report

- final build rc: 0
- patch: 9 files changed, 104 insertions(+), 5 deletions(-)

| iter | build rc | errors | rules matched | edits |
|---|---|---|---|---|
| 1 | 1 | 15 | qnx-libcxx-abi-namespace, qnx-unexpected-platform, qnx-unwind-gnu-source | 7 |
| 2 | 1 | 2 | qnx-elf-h-location, qnx-link-h-location | 4 |
| 3 | 0 | 0 | - | 0 |

## Edits

- `src/platform/platform.hpp` — treat __QNX__ like __linux (ELF + POSIX) in the platform switch (qnx-unexpected-platform)
- `cmake/has_unwind.cpp` — define _GNU_SOURCE before <unwind.h> on QNX (qnx-unwind-gnu-source)
- `src/unwind/unwind_with_unwind.cpp` — define _GNU_SOURCE before <unwind.h> on QNX (qnx-unwind-gnu-source)
- `src/binary/object.cpp` — read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX (qnx-proc-self-exe)
- `src/binary/safe_dl.cpp` — read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX (qnx-proc-self-exe)
- `src/platform/program_name.hpp` — read /proc/self/exefile instead of readlink(/proc/self/exe) on QNX (qnx-proc-self-exe)
- `src/platform/memory_mapping.cpp` — generate Linux-format maps from /proc/self/pmap on QNX (qnx-proc-self-maps)
- `src/binary/elf.cpp` — use <sys/elf.h> on QNX instead of <elf.h> (qnx-elf-h-location)
- `cmake/has_dladdr1.cpp` — use <sys/link.h> on QNX instead of <link.h> (qnx-link-h-location)
- `src/binary/object.cpp` — use <sys/link.h> on QNX instead of <link.h> (qnx-link-h-location)
- `src/binary/safe_dl.cpp` — use <sys/link.h> on QNX instead of <link.h> (qnx-link-h-location)
