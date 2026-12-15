#pragma once
#include <stdint.h>
#include "controls.h"
typedef struct {
    const char *ip,*code,*status,*notice; int seconds,sd,usb,network_ready;
} HnView;
void hn_render(const HnView *view,const HnControls *controls);
const uint16_t *hn_render_pixels(void);
