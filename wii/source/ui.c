#include "ui.h"
#include "ui_assets.h"
#include "version.h"
#include <gccore.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <math.h>
static void *frames[2];static int current;static GXRModeObj *mode;
static uint16_t canvas[640*480];
static uint16_t color(int r,int g,int b){return (uint16_t)(((r>>3)<<11)|((g>>2)<<5)|(b>>3));}
static void text(int x,int y,const char *s,int scale,int r,int g,int b){
    for(;*s;s++,x+=11*scale){unsigned char c=(unsigned char)*s;if(c<32||c>126)c='?';
        for(int gy=0;gy<24;gy++)for(int gx=0;gx<16;gx++){
            int a=hn_font[(c-32)*384+gy*16+gx];if(!a)continue;
            for(int dy=0;dy<scale;dy++)for(int dx=0;dx<scale;dx++){
                int px=x+gx*scale+dx,py=y+gy*scale+dy;if(px<0||py<0||px>=640||py>=480)continue;
                uint16_t old=canvas[py*640+px];int rr=((old>>11)&31)*255/31,gg=((old>>5)&63)*255/63,bb=(old&31)*255/31;
                canvas[py*640+px]=color((r*a+rr*(255-a))/255,(g*a+gg*(255-a))/255,(b*a+bb*(255-a))/255);
            }
        }
    }
}
void hn_ui_init(void){
    VIDEO_Init();mode=VIDEO_GetPreferredMode(NULL);
    frames[0]=MEM_K0_TO_K1(SYS_AllocateFramebuffer(mode));frames[1]=MEM_K0_TO_K1(SYS_AllocateFramebuffer(mode));
    VIDEO_Configure(mode);VIDEO_SetNextFramebuffer(frames[0]);VIDEO_SetBlack(FALSE);VIDEO_Flush();VIDEO_WaitVSync();
    if(mode->viTVMode&VI_NON_INTERLACE)VIDEO_WaitVSync();
}
void hn_ui_draw(const char *ip,const char *code,int seconds,const char *status,int sd,int usb,const char *footer){
    memcpy(canvas,hn_background,sizeof canvas);
    text(161,48,"HN Connect",2,8,59,114);
    text(164,96,"Heivoli Network",1,70,105,139);
    text(100,155,status,1,18,119,119);
    char line[80];snprintf(line,sizeof line,"%s : 35021",ip);text(116,192,line,1,11,54,102);
    char digits[16];snprintf(digits,sizeof digits,"%.3s %.3s",code,code+3);text(208,227,digits,3,7,60,123);
    snprintf(line,sizeof line,"Code temporaire - %02d:%02d",seconds/60,seconds%60);text(177,295,line,1,79,109,139);
    text(96,356,sd?"SD disponible":"SD absente",1,32,89,129);
    text(348,356,usb?"USB disponible":"USB absent",1,32,89,129);
    text(193,411,footer,1,17,70,120);
    text(47,453,"v" HN_VERSION " | SD/USB uniquement | Aucun acces NAND",1,74,114,144);
}
void hn_ui_present(void){
    current^=1;uint32_t *fb=frames[current];int width=mode->fbWidth,height=mode->xfbHeight;
    for(int y=0;y<height;y++)for(int x=0;x<width;x+=2){
        int r[2],g[2],b[2],luma[2];
        for(int i=0;i<2;i++){
            uint16_t c=canvas[(y*480/height)*640+(x+i)*640/width];
            r[i]=((c>>11)&31)*255/31;g[i]=((c>>5)&63)*255/63;b[i]=(c&31)*255/31;
            luma[i]=((66*r[i]+129*g[i]+25*b[i]+128)>>8)+16;
        }
        int rr=(r[0]+r[1])/2,gg=(g[0]+g[1])/2,bb=(b[0]+b[1])/2;
        int cb=((-38*rr-74*gg+112*bb+128)>>8)+128,cr=((112*rr-94*gg-18*bb+128)>>8)+128;
        fb[y*width/2+x/2]=(uint32_t)((luma[0]<<24)|(cb<<16)|(luma[1]<<8)|cr);
    }
    VIDEO_SetNextFramebuffer(frames[current]);VIDEO_Flush();VIDEO_WaitVSync();
}
