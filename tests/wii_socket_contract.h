/* Exercise libogc's stricter accept API on the POSIX test host.
   See devkitPro/libogc libogc/network_wii.c: net_accept rejects null args.
   This header is forced into the contract build only, never the Wii build. */
#pragma once
#include <errno.h>
#include <stdint.h>
#include <sys/socket.h>
#include <netinet/in.h>
static inline int hn_contract_accept(int socket_fd,struct sockaddr *address,socklen_t *length){
    if(!address||!length||*length<sizeof(struct sockaddr_in)||((uintptr_t)address&31)){
        errno=EINVAL;return -1;
    }
    return accept(socket_fd,address,length);
}
#define accept hn_contract_accept
