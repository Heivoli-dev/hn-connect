#include "ui.h"
#include <gccore.h>
#include <stdint.h>
static void *frames[2];static int current;static GXRModeObj *mode;
static uint32_t yuv[65536];
void hn_ui_init(void){
    VIDEO_Init();mode=VIDEO_GetPreferredMode(NULL);
    frames[0]=MEM_K0_TO_K1(SYS_AllocateFramebuffer(mode));frames[1]=MEM_K0_TO_K1(SYS_AllocateFramebuffer(mode));
    /* Convert once, not per pixel per frame: 30 Hz pointer feedback on Wii CPU. */
    for(unsigned c=0;c<65536;c++){
        int r=((c>>11)&31)*255/31,g=((c>>5)&63)*255/63,b=(c&31)*255/31;
        int y=((66*r+129*g+25*b+128)>>8)+16;
        int u=((-38*r-74*g+112*b+128)>>8)+128,v=((112*r-94*g-18*b+128)>>8)+128;
        yuv[c]=((uint32_t)y<<24)|((uint32_t)u<<16)|(uint32_t)v;
    }
    VIDEO_Configure(mode);VIDEO_SetNextFramebuffer(frames[0]);VIDEO_SetBlack(FALSE);VIDEO_Flush();VIDEO_WaitVSync();
    if(mode->viTVMode&VI_NON_INTERLACE)VIDEO_WaitVSync();
}
void hn_ui_draw(const HnView *view,const HnControls *controls){hn_render(view,controls);}
void hn_ui_present(void){
    current^=1;uint32_t *fb=frames[current];int width=mode->fbWidth,height=mode->xfbHeight;
    const uint16_t *pixels=hn_render_pixels();
    for(int y=0;y<height;y++){
        const uint16_t *row=pixels+(y*480/height)*640;
        if(width==640){
            for(int x=0;x<640;x+=2){uint32_t a=yuv[row[x]],b=yuv[row[x+1]];
                fb[y*320+x/2]=(a&0xff000000)|((b>>16)&0xff00)|((((a&0x00ff00ff)+(b&0x00ff00ff))>>1)&0x00ff00ff);
            }
        }else for(int x=0;x<width;x+=2){uint32_t a=yuv[row[x*640/width]],b=yuv[row[(x+1)*640/width]];
            fb[y*width/2+x/2]=(a&0xff000000)|((b>>16)&0xff00)|((((a&0x00ff00ff)+(b&0x00ff00ff))>>1)&0x00ff00ff);
        }
    }
    VIDEO_SetNextFramebuffer(frames[current]);VIDEO_Flush();VIDEO_WaitVSync();VIDEO_WaitVSync();
}
