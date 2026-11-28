// Characterise ipc:// bind/unbind on QNX: wildcard vs explicit path, and what ZMQ_LAST_ENDPOINT reports.
#include <zmq.h>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>
int main() {
    void* ctx = zmq_ctx_new();
    const char* eps[] = {"ipc://*", "ipc:///tmp/pw-probe.ipc", "ipc://@pw-abstract"};
    for (const char* e : eps) {
        void* s = zmq_socket(ctx, ZMQ_PAIR);
        int rc = zmq_bind(s, e);
        int berr = errno;
        char last[512] = {0};
        size_t n = sizeof(last);
        zmq_getsockopt(s, ZMQ_LAST_ENDPOINT, last, &n);
        struct stat st;
        int exists = (strncmp(last, "ipc://", 6) == 0 && stat(last + 6, &st) == 0);
        printf("bind %-28s rc=%d errno=%d(%s) last=%s file_exists=%d\n", e, rc, rc ? berr : 0, rc ? strerror(berr) : "-", last, exists);
        if (rc == 0) {
            rc = zmq_unbind(s, last);
            printf("  unbind(last) rc=%d errno=%d(%s)\n", rc, rc ? errno : 0, rc ? strerror(errno) : "-");
        }
        zmq_close(s);
    }
    zmq_ctx_term(ctx);
    return 0;
}
