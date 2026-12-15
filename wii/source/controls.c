#include "controls.h"
#include <math.h>
#include <string.h>
static float clamp(float x,float lo,float hi){return x<lo?lo:x>hi?hi:x;}
int hn_buttons(int screen,HnButton b[3]){
    if(screen==HN_HOME){
        b[0]=(HnButton){48,390,166,43,"Connexion",HN_CONNECTION_PAGE};
        b[1]=(HnButton){237,390,166,43,"Manette",HN_CONTROLLER_PAGE};
        b[2]=(HnButton){426,390,166,43,"Quitter",HN_QUIT_PROMPT};return 3;
    }
    if(screen==HN_RECOVERY){
        b[0]=(HnButton){48,390,166,43,"Conserver",HN_KEEP_UPDATE};
        b[1]=(HnButton){237,390,166,43,"Restaurer",HN_RESTORE_PROMPT};
        b[2]=(HnButton){426,390,166,43,"Quitter",HN_QUIT_PROMPT};return 3;
    }
    b[0]=(HnButton){120,390,184,43,screen==HN_QUIT_CONFIRM||screen==HN_RESTORE_CONFIRM?"Annuler":"Retour",HN_BACK};
    b[1]=(HnButton){336,390,184,43,screen==HN_RESTORE_CONFIRM?"Restaurer":"Quitter",screen==HN_RESTORE_CONFIRM?HN_RESTORE:screen==HN_QUIT_CONFIRM?HN_QUIT:HN_QUIT_PROMPT};return 2;
}
void hn_controls_init(HnControls *s,int recovery){memset(s,0,sizeof *s);s->recovery=recovery;s->screen=recovery?HN_RECOVERY:HN_HOME;s->x=320;s->y=240;s->hover=-1;}
void hn_controls_kept_update(HnControls *s){s->recovery=0;s->screen=HN_HOME;s->focus=0;}
static int activate(HnControls *s,int action){
    int page=-1;
    if(action==HN_CONNECTION_PAGE)page=HN_CONNECTION;
    else if(action==HN_CONTROLLER_PAGE)page=HN_CONTROLLER;
    else if(action==HN_QUIT_PROMPT)page=HN_QUIT_CONFIRM;
    else if(action==HN_RESTORE_PROMPT)page=HN_RESTORE_CONFIRM;
    else if(action==HN_BACK)page=s->recovery?HN_RECOVERY:HN_HOME;
    if(page>=0){s->screen=page;s->focus=0;s->hover=-1;memset(s->glow,0,sizeof s->glow);return HN_NONE;}
    return action;
}
int hn_controls_step(HnControls *s,const HnInput *in){
    float dt=clamp(isfinite(in->dt_ms)?in->dt_ms:16.67f,1,50);s->time_ms+=dt;s->connected=in->connected;
    if(!in->connected){s->pointer_visible=0;s->had_ir=0;s->tilt_held=0;return HN_NONE;}
    if(in->down&HN_HOME_KEY)return HN_QUIT;
    if(in->down&HN_B)return activate(s,s->screen==HN_RECOVERY?HN_RESTORE_PROMPT:HN_BACK);
    HnButton b[3];int count=hn_buttons(s->screen,b);
    int previous=(in->down&(HN_LEFT|HN_UP))!=0,next=(in->down&(HN_RIGHT|HN_DOWN))!=0;
    if(previous||next){s->mode=HN_DPAD;s->focus=(s->focus+(next?1:count-1))%count;}
    int ir=in->ir_valid&&isfinite(in->ir_x)&&isfinite(in->ir_y)&&in->ir_x>=0&&in->ir_x<640&&in->ir_y>=0&&in->ir_y<480;
    int tilt=(in->held&HN_TILT_KEY)&&isfinite(in->roll)&&isfinite(in->pitch);
    if(tilt){
        if(!s->tilt_held){s->roll_origin=in->roll;s->pitch_origin=in->pitch;}
        s->mode=HN_TILT;
        float dx=clamp(in->roll-s->roll_origin,-35,35),dy=clamp(in->pitch-s->pitch_origin,-35,35);
        if(fabsf(dx)>3)s->x=clamp(s->x+dx*.32f*dt/16.67f,4,632);
        if(fabsf(dy)>3)s->y=clamp(s->y+dy*.32f*dt/16.67f,4,470);
    }else if(ir){
        if(s->mode==HN_TILT)s->mode=HN_IR;
        float move=fabsf(in->ir_x-s->last_ir_x)+fabsf(in->ir_y-s->last_ir_y);
        if(!previous&&!next&&(!s->had_ir||move>3))s->mode=HN_IR;
        if(s->mode==HN_IR){float a=dt/(35+dt);s->x+=(in->ir_x-s->x)*a;s->y+=(in->ir_y-s->y)*a;}
    }else if(s->mode==HN_IR||s->mode==HN_TILT){s->mode=HN_DPAD;}
    s->tilt_held=tilt;s->had_ir=ir;if(ir){s->last_ir_x=in->ir_x;s->last_ir_y=in->ir_y;}
    s->pointer_visible=s->mode==HN_TILT||(s->mode==HN_IR&&ir);s->hover=-1;
    if(s->pointer_visible){for(int i=0;i<count;i++)if(s->x>=b[i].x&&s->x<b[i].x+b[i].w&&s->y>=b[i].y&&s->y<b[i].y+b[i].h){s->hover=i;s->focus=i;break;}}
    else s->hover=s->focus;
    for(int i=0;i<3;i++){float target=i==s->hover?1:0;s->glow[i]+=(target-s->glow[i])*dt/(75+dt);}
    if((in->down&HN_A)&&s->hover>=0)return activate(s,b[s->hover].action);
    return HN_NONE;
}
