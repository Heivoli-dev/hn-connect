#include "renderer.h"
#include "ui_assets.h"
#include "version.h"
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
static uint16_t canvas[640*480];
static uint16_t color(int r,int g,int b){return (uint16_t)(((r>>3)<<11)|((g>>2)<<5)|(b>>3));}
static void pixel(int x,int y,int r,int g,int b,int a){
    if(x<0||y<0||x>=640||y>=480||a<=0)return;
    if(a>=255){canvas[y*640+x]=color(r,g,b);return;}
    uint16_t old=canvas[y*640+x];
    int rr=((old>>11)&31)*255/31,gg=((old>>5)&63)*255/63,bb=(old&31)*255/31;
    canvas[y*640+x]=color((r*a+rr*(255-a))/255,(g*a+gg*(255-a))/255,(b*a+bb*(255-a))/255);
}
static unsigned codepoint(const char **text){
    const unsigned char *s=(const unsigned char*)*text;unsigned c=*s++;
    if(c>=0xc2&&c<=0xdf&&s[0]>=0x80&&s[0]<=0xbf){c=((c&31)<<6)|(s[0]&63);s++;}
    else if(c>=0xe0&&c<=0xef&&s[0]&&s[1]&&(s[0]&0xc0)==0x80&&(s[1]&0xc0)==0x80){c=((c&15)<<12)|((s[0]&63)<<6)|(s[1]&63);s+=2;}
    else if(c>=128)c='?';
    *text=(const char*)s;return c;
}
static int glyph(unsigned c){for(size_t i=0;i<sizeof hn_codepoints/sizeof *hn_codepoints;i++)if(hn_codepoints[i]==c)return (int)i;return '?' - 32;}
static int text_width(const char *text,int font){int width=0;while(*text)width+=hn_fonts[font].advance[glyph(codepoint(&text))];return width;}
static void text(int x,int y,const char *s,int font,int r,int g,int b,int maximum){
    const HnFont *f=&hn_fonts[font];int start=x;
    while(*s){int i=glyph(codepoint(&s));if(x+f->advance[i]>start+maximum)break;
        const uint8_t *p=f->pixels+(size_t)i*f->width*f->height;
        for(int gy=0;gy<f->height;gy++)for(int gx=0;gx<f->width;gx++){int a=p[gy*f->width+gx];if(a)pixel(x+gx,y+gy,r,g,b,a);}
        x+=f->advance[i];
    }
}
static void center(int middle,int y,const char *s,int font,int r,int g,int b,int maximum){int w=text_width(s,font);text(middle-(w>maximum?maximum:w)/2,y,s,font,r,g,b,maximum);}
static void rounded(int left,int top,int width,int height,int radius,int r,int g,int b,int opacity){
    for(int y=top;y<top+height;y++)for(int x=left;x<left+width;x++){
        float dx=x<left+radius?left+radius-x-.5f:x>=left+width-radius?x-(left+width-radius)+.5f:0;
        float dy=y<top+radius?top+radius-y-.5f:y>=top+height-radius?y-(top+height-radius)+.5f:0;
        float coverage=1;
        if(dx&&dy){float distance=sqrtf(dx*dx+dy*dy);coverage=radius+.5f-distance;if(coverage<0)coverage=0;if(coverage>1)coverage=1;}
        pixel(x,y,r,g,b,(int)(opacity*coverage));
    }
}
static void body_line(int y,const char *s){text(76,y,s,1,43,79,113,490);}
static void cursor(float fx,float fy){
    int x=(int)fx-20,y=(int)fy-3;
    for(int py=0;py<52;py++)for(int px=0;px<48;px++){
        const uint8_t *p=hn_hand_cursor+(py*48+px)*4;
        if(p[3])pixel(x+px,y+py,p[0],p[1],p[2],p[3]);
    }
}
void hn_render(const HnView *v,const HnControls *c){
    memcpy(canvas,hn_background,sizeof canvas);
    text(128,28,"HN Connect",3,8,59,114,335);
    text(129,68,"Heivoli Network",0,79,108,140,270);
    rounded(508,42,83,28,13,255,255,255,220);
    center(549,46,"v" HN_VERSION,0,66,103,143,80);
    int connected=strstr(v->status,"PC connecte")!=NULL,transfer=strstr(v->status,"Transfert")!=NULL;
    rounded(65,115,12,12,6,connected?14:transfer?3:65,connected?173:transfer?158:143,connected?117:transfer?222:204,255);
    const char *status=connected?"PC connecté • session active":v->status;
    text(89,107,v->notice&&*v->notice?v->notice:status,1,27,105,117,480);
    if(c->screen==HN_HOME){
        char line[96];snprintf(line,sizeof line,"%s  •  Port 35021",v->ip);center(320,170,line,2,14,62,112,505);
        char digits[24];snprintf(digits,sizeof digits,"%.3s %.3s",v->code,v->code+3);center(320,208,digits,4,6,64,126,470);
        snprintf(line,sizeof line,"Code temporaire • %02d:%02d",v->seconds/60,v->seconds%60);center(320,293,line,0,79,109,139,470);
        center(180,344,v->sd?"Carte SD disponible":"Carte SD absente",1,32,89,129,244);
        center(460,344,v->usb?"USB disponible":"USB absent",1,32,89,129,244);
    }else{
        rounded(48,154,544,222,23,248,252,255,255);
        if(c->screen==HN_CONNECTION){
            center(320,166,"Connexion depuis Windows",2,12,65,123,490);
            body_line(208,"1. Connectez le PC au même réseau local.");
            char line[96];snprintf(line,sizeof line,"2. Adresse Wii : %s",v->ip);body_line(238,line);
            body_line(268,"3. Port : 35021 • entrez le code affiché à l’accueil.");
            body_line(307,"Les transferts restent sur votre réseau local.");
            text(76,342,"Carte SD et USB uniquement • aucun accès NAND",0,84,115,142,490);
        }else if(c->screen==HN_CONTROLLER){
            center(320,164,"Votre Wiimote, votre curseur",2,12,65,123,490);
            body_line(204,"Pointez la barre de capteurs pour viser l’écran.");
            body_line(235,"Sans barre : maintenez 1 et inclinez la Wiimote.");
            body_line(266,"A : sélectionner • B : retour • HOME : quitter");
            body_line(297,"La croix directionnelle sélectionne aussi les boutons.");
            const char *mode=c->mode==HN_IR?"Pointeur infrarouge actif":c->mode==HN_TILT?"Inclinaison active • relâchez 1 pour recalibrer":"Croix directionnelle • aucun MotionPlus nécessaire";
            center(320,341,mode,0,53,123,163,490);
        }else if(c->screen==HN_RECOVERY){
            center(320,172,"Nouvelle version installée",2,12,65,123,490);
            body_line(220,"Conserver : valider cette mise à jour.");
            body_line(253,"Restaurer : revenir à la version précédente.");
            body_line(292,"Votre ancienne version est sauvegardée sur la SD.");
            text(76,340,"Pointez un bouton et appuyez sur A, ou utilisez la croix.",0,84,115,142,490);
        }else if(c->screen==HN_RESTORE_CONFIRM){
            center(320,181,"Restaurer l’ancienne version ?",2,12,65,123,490);
            center(320,244,"Le programme précédent remplacera HN Connect sur la SD.",1,43,79,113,490);
            center(320,288,"Les autres fichiers de la carte ne sont pas modifiés.",1,43,79,113,490);
        }else{
            center(320,187,"Quitter HN Connect ?",3,12,65,123,490);
            center(320,254,"La connexion PC sera fermée.",1,43,79,113,490);
            center(320,291,"Attendez la fin d’un transfert avant de quitter.",1,43,79,113,490);
        }
    }
    HnButton buttons[3];int count=hn_buttons(c->screen,buttons);
    for(int i=0;i<count;i++){
        HnButton b=buttons[i];float h=c->glow[i];
        rounded((int)b.x,(int)b.y+2,(int)b.w,(int)b.h,16,75,126,168,28);
        rounded((int)b.x,(int)b.y,(int)b.w,(int)b.h,16,(int)(245-224*h),(int)(251-114*h),(int)(255-12*h),255);
        rounded((int)b.x+2,(int)b.y+2,(int)b.w-4,2,1,255,255,255,(int)(190-50*h));
        center((int)(b.x+b.w/2),(int)b.y+7,b.label,2,h>.5f?255:24,h>.5f?255:76,h>.5f?255:129,(int)b.w-12);
    }
    const char *help=!c->connected?"Connectez une Wiimote pour utiliser l’interface":c->mode==HN_IR?"Pointeur IR • A sélectionner • B retour":c->mode==HN_TILT?"Inclinaison active • A sélectionner • relâchez 1 pour recalibrer":"A sélectionner • 1 + inclinaison • croix directionnelle";
    center(320,443,help,0,72,108,142,555);
    if(c->pointer_visible)cursor(c->x,c->y);
}
const uint16_t *hn_render_pixels(void){return canvas;}
