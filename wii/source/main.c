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
static char ip[16]="Reseau...";
static int sd_available,usb_available;
static char network_error[64]="Erreur reseau";
static void reset(u32 irq,void *ctx){(void)irq;(void)ctx;stop=1;}
static void power(void){stop=2;}
static void *serve(void *unused){
    (void)unused;char mask[16],gw[16],address[16]={0};
    int result=if_config(address,mask,gw,TRUE,10);
    if(result<0){snprintf(network_error,sizeof network_error,"Reseau : erreur %d",result);ready=-1;return NULL;}
    snprintf(ip,sizeof ip,"%s",address);ready=1;
    hn_serve(35021,"sd:","usb:",NULL);ready=-2;return NULL;
}
static int exists(const char *path){struct stat st;return !stat(path,&st);}
int main(void){
    hn_ui_init();WPAD_Init();SYS_SetResetCallback(reset);SYS_SetPowerCallback(power);
    hn_pairing_init((uint32_t)gettime());fatInitDefault();
    sd_available=exists("sd:/");usb_available=exists("usb:/");
    /* Only these fixed application files participate in update recovery. */
    const char *boot="sd:/apps/hn-connect/boot.dol",*backup="sd:/apps/hn-connect/boot.dol.bak";
    const char *stage="sd:/apps/hn-connect/boot.dol.next";
    remove(stage); /* An incomplete download never replaces boot.dol. */
    int backup_pending=exists(backup);
    lwp_t thread;int launched=0;unsigned frame=0;char code[7];
    for(;;){
        WPAD_ScanPads();u32 pressed=WPAD_ButtonsDown(0);
        if((pressed&WPAD_BUTTON_HOME)||stop)break;
        if(backup_pending){
            if(pressed&WPAD_BUTTON_A){if(!remove(backup))backup_pending=0;}
            if(pressed&WPAD_BUTTON_B){
                const char *rejected="sd:/apps/hn-connect/boot.dol.rejected";
                remove(rejected);
                if(!rename(boot,rejected)){
                    if(!rename(backup,boot))break;
                    rename(rejected,boot);
                }
            }
        }else if(!launched){
            launched=1;
            int result=LWP_CreateThread(&thread,serve,NULL,NULL,128*1024,50);
            if(result<0){snprintf(network_error,sizeof network_error,"Thread : erreur %d",result);ready=-1;}
        }
        if(frame++%30==0){
            hn_pairing_code(code);
            const char *status=backup_pending?"A: valider / B: restaurer":ready==-1?network_error:ready==0?"Connexion au reseau...":hn_status();
            hn_ui_draw(ip,code,hn_pairing_remaining(),status,sd_available,usb_available,
                       backup_pending?"A garder / B restaurer":"HOME Quitter");
            hn_ui_present();
        }else VIDEO_WaitVSync();
    }
    if(stop==2)SYS_ResetSystem(SYS_POWEROFF,0,0);
    exit(0);
}
