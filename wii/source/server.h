#pragma once
#include <stdint.h>
/* All network I/O runs in one dedicated thread. The UI never accesses sockets. */
int hn_serve(int port, const char *sd, const char *usb, const char *fixed_code);
void hn_pairing_init(uint32_t seed);
void hn_pairing_code(char code[7]);
int hn_pairing_remaining(void);
const char *hn_status(void);

int hn_transfer_active(void);
