#include <gccore.h>
#include <wiiuse/wpad.h>
#include <fat.h>
#include <network.h>
#include <ogc/lwp.h>
#include <ogc/lwp_watchdog.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/stat.h>
#include <unistd.h>
#include "server.h"
#include "ui.h"
static volatile int ready,stop;
static char ip[16]="Réseau…";
static int sd_available,usb_available;
static char network_error[64]="Erreur réseau";
static void reset(u32 irq,void *ctx){(void)irq;(void)ctx;stop=1;}
static void power(void){stop=2;}
static void *serve(void *unused){
    (void)unused;char mask[16],gw[16],address[16]={0};
    int result=if_config(address,mask,gw,TRUE,10);
    if(result<0){snprintf(network_error,sizeof network_error,"Réseau : erreur %d",result);ready=-1;return NULL;}
    snprintf(ip,sizeof ip,"%s",address);ready=1;
    hn_serve(35021,"sd:","usb:",NULL);ready=-2;return NULL;
}
static int exists(const char *path){struct stat st;return !stat(path,&st);}
static uint32_t keys(u32 buttons){
    uint32_t k=0;
    if(buttons&WPAD_BUTTON_A)k|=HN_A;
    if(buttons&WPAD_BUTTON_B)k|=HN_B;
    if(buttons&WPAD_BUTTON_HOME)k|=HN_HOME_KEY;
    if(buttons&WPAD_BUTTON_1)k|=HN_TILT_KEY;
    if(buttons&WPAD_BUTTON_LEFT)k|=HN_LEFT;
    if(buttons&WPAD_BUTTON_RIGHT)k|=HN_RIGHT;
    if(buttons&WPAD_BUTTON_UP)k|=HN_UP;
    if(buttons&WPAD_BUTTON_DOWN)k|=HN_DOWN;
    return k;
}
int main(void){
    hn_ui_init();WPAD_Init();
    WPAD_SetDataFormat(WPAD_CHAN_0,WPAD_FMT_BTNS_ACC_IR);
    WPAD_SetVRes(WPAD_CHAN_0,640,480);
    SYS_SetResetCallback(reset);SYS_SetPowerCallback(power);
    hn_pairing_init((uint32_t)gettime());fatInitDefault();
    sd_available=exists("sd:/");usb_available=exists("usb:/");
    const char *boot="sd:/apps/hn-connect/boot.dol",*backup="sd:/apps/hn-connect/boot.dol.bak";
    const char *stage="sd:/apps/hn-connect/boot.dol.next";
    remove(stage);
    int backup_pending=exists(backup);
    HnControls controls;hn_controls_init(&controls,backup_pending);
    lwp_t thread;int launched=0,controller_present=0;char code[7],notice[96]="";
    u64 last=gettime(),rumble_until=0,notice_until=0;
    for(;;){
        u64 now=gettime();float dt=(float)ticks_to_millisecs(now-last);last=now;
        WPAD_ScanPads();u32 expansion=0;
        int remote_present=WPAD_Probe(0,&expansion)==WPAD_ERR_NONE;
        if(remote_present&&!controller_present){WPAD_SetDataFormat(0,WPAD_FMT_BTNS_ACC_IR);WPAD_SetVRes(0,640,480);}
        controller_present=remote_present;WPADData *data=WPAD_Data(WPAD_CHAN_0);
        HnInput input={0};input.dt_ms=dt;
        if(remote_present&&data&&data->err==WPAD_ERR_NONE){
            input.connected=1;input.down=keys(WPAD_ButtonsDown(0));input.held=keys(WPAD_ButtonsHeld(0));
            input.ir_valid=data->ir.valid;input.ir_x=(float)data->ir.x;input.ir_y=(float)data->ir.y;
            input.roll=data->orient.roll;input.pitch=data->orient.pitch;
        }
        if(stop)break;
        int action=hn_controls_step(&controls,&input);
        if(action==HN_QUIT){
            if(!hn_transfer_active())break;
            snprintf(notice,sizeof notice,"Attendez la fin du transfert avant de quitter.");notice_until=now+millisecs_to_ticks(2400);
        }
        if(input.down&HN_A){WPAD_Rumble(0,1);rumble_until=now+millisecs_to_ticks(65);}
        if(rumble_until&&now>=rumble_until){WPAD_Rumble(0,0);rumble_until=0;}
        if(action==HN_KEEP_UPDATE&&backup_pending){
            if(!remove(backup)){backup_pending=0;hn_controls_kept_update(&controls);}
            else {snprintf(notice,sizeof notice,"Impossible de valider la sauvegarde SD.");notice_until=now+millisecs_to_ticks(3000);}
        }
        if(action==HN_RESTORE&&backup_pending){
            const char *rejected="sd:/apps/hn-connect/boot.dol.rejected";remove(rejected);
            if(!rename(boot,rejected)){
                if(!rename(backup,boot))break;
                rename(rejected,boot);
            }
            snprintf(notice,sizeof notice,"Restauration impossible. Vérifiez la carte SD.");notice_until=now+millisecs_to_ticks(3000);
        }
        if(!backup_pending&&!launched){
            launched=1;int result=LWP_CreateThread(&thread,serve,NULL,NULL,128*1024,50);
            if(result<0){snprintf(network_error,sizeof network_error,"Thread : erreur %d",result);ready=-1;}
        }
        hn_pairing_code(code);
        const char *status=backup_pending?"Validez ou restaurez la mise à jour":ready==-1?network_error:ready==0?"Connexion au réseau…":hn_status();
        HnView view={ip,code,status,now<notice_until?notice:"",hn_pairing_remaining(),sd_available,usb_available,ready==1};
        hn_ui_draw(&view,&controls);hn_ui_present();
    }
    WPAD_Rumble(0,0);
    if(stop==2)SYS_ResetSystem(SYS_POWEROFF,0,0);
    exit(0);
}
