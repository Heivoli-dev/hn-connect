#include "../wii/source/controls.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
static HnInput input(void){HnInput i={0};i.connected=1;i.dt_ms=33;return i;}
int main(void){
    HnControls s;HnInput i=input();hn_controls_init(&s,0);
    i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_NONE);assert(s.screen==HN_CONNECTION);
    i.down=HN_B;hn_controls_step(&s,&i);assert(s.screen==HN_HOME);
    i.down=HN_RIGHT;hn_controls_step(&s,&i);assert(s.focus==1);
    i.down=HN_A;hn_controls_step(&s,&i);assert(s.screen==HN_CONTROLLER);
    i.down=HN_B;hn_controls_step(&s,&i);i.down=HN_LEFT;hn_controls_step(&s,&i);assert(s.focus==2);
    i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_NONE);assert(s.screen==HN_QUIT_CONFIRM);
    assert(s.focus==0);assert(hn_controls_step(&s,&i)==HN_NONE);assert(s.screen==HN_HOME);
    i.down=HN_HOME_KEY;assert(hn_controls_step(&s,&i)==HN_QUIT);
    hn_controls_init(&s,0);i=input();i.ir_valid=1;i.ir_x=320;i.ir_y=412;
    for(int n=0;n<20;n++)hn_controls_step(&s,&i);
    assert(s.mode==HN_IR&&s.hover==1&&s.pointer_visible);
    i.down=HN_A;hn_controls_step(&s,&i);assert(s.screen==HN_CONTROLLER);
    i=input();i.ir_valid=1;i.ir_x=400;i.ir_y=200;i.down=HN_A;
    hn_controls_init(&s,0);for(int n=0;n<20;n++)hn_controls_step(&s,&i);assert(s.screen==HN_HOME); /* No invisible hitbox. */
    i=input();i.held=HN_TILT_KEY;i.roll=10;i.pitch=20;hn_controls_init(&s,0);
    hn_controls_step(&s,&i);float x=s.x,y=s.y;assert(s.mode==HN_TILT&&s.pointer_visible);
    i.roll=12;i.pitch=22;hn_controls_step(&s,&i);assert(s.x==x&&s.y==y); /* Deadzone. */
    i.roll=35;i.pitch=45;hn_controls_step(&s,&i);assert(s.x>x&&s.y>y);
    for(int n=0;n<100;n++){
        hn_controls_step(&s,&i);
    }
    assert(s.x<=632&&s.y<=470);
    i.held=0;hn_controls_step(&s,&i);assert(s.mode==HN_DPAD&&!s.pointer_visible);
    i.held=HN_TILT_KEY;hn_controls_step(&s,&i);x=s.x;hn_controls_step(&s,&i);assert(s.x==x); /* Recalibrate. */
    i.roll=NAN;hn_controls_step(&s,&i);assert(isfinite(s.x)&&isfinite(s.y));
    i.connected=0;i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_NONE&&!s.pointer_visible);
    hn_controls_init(&s,1);i=input();i.down=HN_B;assert(hn_controls_step(&s,&i)==HN_NONE);assert(s.screen==HN_RESTORE_CONFIRM&&s.focus==0);
    i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_NONE);assert(s.screen==HN_RECOVERY); /* Default cancels restore. */
    i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_KEEP_UPDATE);hn_controls_kept_update(&s);assert(!s.recovery&&s.screen==HN_HOME);
    hn_controls_init(&s,1);i.down=HN_B;hn_controls_step(&s,&i);i.down=HN_RIGHT;hn_controls_step(&s,&i);i.down=HN_A;assert(hn_controls_step(&s,&i)==HN_RESTORE);
    puts("Wiimote : pointeur IR, inclinaison, calibration, croix, clics et confirmations OK");return 0;
}
