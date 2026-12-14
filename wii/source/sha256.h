#pragma once
#include <stddef.h>
#include <stdint.h>
typedef struct { uint32_t h[8]; uint64_t bytes; unsigned char block[64]; size_t used; } hn_sha256;
void hn_sha_init(hn_sha256 *s);
void hn_sha_add(hn_sha256 *s, const void *data, size_t size);
void hn_sha_end(hn_sha256 *s, char hex[65]);
