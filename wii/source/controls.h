#pragma once
#include <stdint.h>
enum HnScreen { HN_HOME, HN_CONNECTION, HN_CONTROLLER, HN_QUIT_CONFIRM, HN_RECOVERY, HN_RESTORE_CONFIRM };
enum HnMode { HN_DPAD, HN_IR, HN_TILT };
enum HnAction { HN_NONE, HN_CONNECTION_PAGE, HN_CONTROLLER_PAGE, HN_BACK, HN_QUIT_PROMPT, HN_QUIT, HN_KEEP_UPDATE, HN_RESTORE_PROMPT, HN_RESTORE };
enum HnKeys { HN_A=1, HN_B=2, HN_HOME_KEY=4, HN_LEFT=8, HN_RIGHT=16, HN_UP=32, HN_DOWN=64, HN_TILT_KEY=128 };
typedef struct { float x,y,w,h; const char *label; int action; } HnButton;
typedef struct {
    uint32_t down,held; int connected,ir_valid; float ir_x,ir_y,roll,pitch,dt_ms;
} HnInput;
typedef struct {
    int screen,mode,focus,hover,recovery,pointer_visible,tilt_held,had_ir,connected;
    float x,y,last_ir_x,last_ir_y,roll_origin,pitch_origin,glow[3],time_ms;
} HnControls;
int hn_buttons(int screen,HnButton buttons[3]);
void hn_controls_init(HnControls *state,int recovery);
void hn_controls_kept_update(HnControls *state);
int hn_controls_step(HnControls *state,const HnInput *input);
