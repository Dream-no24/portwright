#!/usr/bin/env bash
# Facts about the installed QNX SDP 8.0 for the rules that were not yet confirmed. Prints only presence/absence and matching header lines.
R=${QNX_SDP_ROOT:-$HOME/qnx800}; T=$R/target/qnx; INC=$T/usr/include
echo "== qnx-no-epoll: epoll headers/symbols"; ls $INC/sys/epoll.h 2>&1 | head -1; grep -rIl "epoll_create" $INC 2>/dev/null | head -3; echo "(none above = no epoll in the SDP headers)"
echo "== qnx-map-anonymous: MAP_ANON / MAP_ANONYMOUS in sys/mman.h"; grep -n -E "MAP_ANON|^#\s*(if|else|endif|elif)" $INC/sys/mman.h | sed -n 1,30p; ls $INC/syslog.h $INC/sys/syslog.h 2>&1 | head -2
echo "== qnx-no-so-peercred: SO_PEERCRED / LOCAL_PEEREID / getpeereid"; grep -rn -E "SO_PEERCRED|LOCAL_PEEREID" $INC 2>/dev/null | head -3; grep -rn "getpeereid" $INC/unistd.h $INC/sys/socket.h 2>/dev/null | head -3
echo "== qnx-dl-pthread-in-libc: libdl / libpthread in the target libraries"; ls $T/x86_64/lib 2>/dev/null | grep -E "^lib(dl|pthread|c|m|socket|regex)\.(so|a)" | tr '\n' ' '; echo; grep -n "dlopen" $INC/dlfcn.h | head -2
echo "== qnx-progname-gnu-source: __progname / getprogname"; grep -rn -E "__progname|getprogname" $INC 2>/dev/null | head -4
echo "== qnx-feature-test-macros: _QNX_SOURCE default"; grep -rn "_QNX_SOURCE" $INC/sys/platform.h $INC/features.h 2>/dev/null | head -4
echo "== qnx-pthread-setname-np: declaration"; grep -n "pthread_setname_np" $INC/pthread.h | head -2
