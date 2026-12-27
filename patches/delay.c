#define _GNU_SOURCE
#include <dlfcn.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
struct packet58 {void *buf; int64_t pts,dts; unsigned char *data; int size;};
int avcodec_send_packet(void *ctx, const struct packet58 *p){
    int (*send)(void *,const struct packet58 *)=dlsym(RTLD_NEXT,"avcodec_send_packet");
    if(!send) return -22;
    if(!p || (!p->size && !p->data)){
        usleep(30000);
    }
    return send(ctx,p);
}
