/* A ported library (cJSON, built unmodified for QNX 8.0 by portwright) used together with QNX native message passing:
 * a server thread owns a channel (ChannelCreate); the client sends a JSON text with MsgSend; the server parses it with cJSON
 * and replies with what it found. Build: qcc -Vgcc_ntox86_64 -o ipc_demo ipc_demo.c -I<cJSON dir> <cJSON build>/libcjson.a -lm */
#include <stdio.h>
#include <string.h>
#include <pthread.h>
#include <sys/neutrino.h>
#include "cJSON.h"
typedef struct { char json[256]; } req_t;
typedef struct { int fields; int ok; char first_key[32]; } rep_t;
static int chid;
static void *server(void *arg) {
    (void)arg; req_t req; struct _msg_info info;
    for (int n = 0; n < 2; n++) {
        int rcvid = MsgReceive(chid, &req, sizeof(req), &info);
        rep_t rep; memset(&rep, 0, sizeof(rep));
        cJSON *root = cJSON_Parse(req.json);
        if (root) { rep.ok = 1; rep.fields = cJSON_GetArraySize(root); cJSON *c = root->child; if (c && c->string) strncpy(rep.first_key, c->string, sizeof(rep.first_key) - 1); cJSON_Delete(root); }
        printf("server: received %d bytes from pid %d via MsgReceive\n", (int)info.msglen, (int)info.pid);
        MsgReply(rcvid, 0, &rep, sizeof(rep));
    }
    return NULL;
}
int main(void) {
    chid = ChannelCreate(0); pthread_t th; pthread_create(&th, NULL, server, NULL);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    const char *msgs[2] = { "{\"name\":\"portwright\",\"target\":\"QNX 8.0\",\"ports\":10}", "{not valid json" };
    for (int i = 0; i < 2; i++) {
        req_t req; rep_t rep; memset(&req, 0, sizeof(req)); strncpy(req.json, msgs[i], sizeof(req.json) - 1);
        int rc = MsgSend(coid, &req, sizeof(req), &rep, sizeof(rep));
        printf("client: MsgSend rc=%d  parsed_ok=%d fields=%d first_key=%s\n", rc, rep.ok, rep.fields, rep.first_key);
    }
    pthread_join(th, NULL); ConnectDetach(coid); ChannelDestroy(chid);
    printf("ipc_demo: done\n"); return 0;
}
