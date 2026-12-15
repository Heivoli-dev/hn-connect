#include "../wii/source/renderer.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc,char **argv){
    if(argc!=3)return 2;
    HnControls c;hn_controls_init(&c,0);c.connected=1;
    int screen=atoi(argv[2]);c.screen=screen;c.mode=HN_IR;c.pointer_visible=1;c.x=screen==0||screen==4?327:420;c.y=413;c.hover=1;c.glow[1]=1;
    HnView v={"192.168.1.26","482916","PC connecte","",272,1,1,1};hn_render(&v,&c);
    FILE *f=fopen(argv[1],"wb");if(!f)return 1;fprintf(f,"P6\n640 480\n255\n");
    const uint16_t *pixels=hn_render_pixels();
    for(int i=0;i<640*480;i++){uint16_t p=pixels[i];unsigned char rgb[3]={((p>>11)&31)*255/31,((p>>5)&63)*255/63,(p&31)*255/31};fwrite(rgb,1,3,f);}
    return fclose(f)!=0;
}
