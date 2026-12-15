#define _POSIX_C_SOURCE 200809L
#include "server.h"
#include "version.h"
#include "sha256.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/time.h>
#ifdef GEKKO
#include <network.h>
#define socket net_socket
#define bind net_bind
#define listen net_listen
#define accept net_accept
#define recv net_recv
#define send net_send
#define setsockopt net_setsockopt
#define closesocket net_close
#else
#include <sys/socket.h>
#include <netinet/in.h>
#define closesocket close
#endif
#define CAP 2048
#define CHUNK 32768
static const char *roots[2];
static unsigned char transfer_buffer[CHUNK]; /* Single client: bounded memory. */
static uint32_t pairing_seed;
static time_t started;
static volatile int state=-2;
static char server_error[64]="Erreur du serveur";
static int fail_server(const char *step,int result){
#ifdef GEKKO
    int code=result;
#else
    int code=errno;
    (void)result;
#endif
    snprintf(server_error,sizeof server_error,"%s : erreur %d",step,code);state=-1;return -1;
}
void hn_pairing_init(uint32_t seed){pairing_seed=seed;started=time(NULL);}
int hn_pairing_remaining(void){return 300-(int)((time(NULL)-started)%300);}
void hn_pairing_code(char code[7]){
    uint32_t x=pairing_seed^(uint32_t)((time(NULL)-started)/300)*0x9e3779b9U;
    x^=x>>16;x*=0x7feb352dU;x^=x>>15;x*=0x846ca68bU;x^=x>>16;
    snprintf(code,7,"%06u",(unsigned)(x%1000000));
}
int hn_transfer_active(void){return state==2;}
const char *hn_status(void){switch(state){case 1:return "PC connecte";case 2:return "Transfert en cours";case 3:return "Mise a jour installee - relancez";case -2:return "Demarrage du serveur";case -1:return server_error;default:return "Pret a se connecter";}}
static int tx(int s,const void *p,size_t n){
    while(n){int k=send(s,p,n,0);if(k<=0)return -1;p=(const char*)p+k;n-=(size_t)k;}return 0;
}
static int rx(int s,void *p,size_t n){
    while(n){int k=recv(s,p,n,0);if(k<=0)return -1;p=(char*)p+k;n-=(size_t)k;}return 0;
}
static int line(int s,char *b,size_t n){
    size_t i=0;while(i+1<n){if(rx(s,b+i,1))return -1;if(b[i]=='\n'){b[i]=0;return 0;}i++;}return -1;
}
static int reply(int s,const char *p,size_t n){
    char h[80];snprintf(h,sizeof h,"OK %llu\n",(unsigned long long)n);
    return tx(s,h,strlen(h))||tx(s,p,n);
}
static void error(int s,const char *msg){char b[256];snprintf(b,sizeof b,"ERR %s\n",msg);tx(s,b,strlen(b));}
static int nib(char c){if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;return -1;}
static int decode(const char *h,char *out){
    size_t n=strlen(h);if(n%2||n/2>=CAP)return -1;
    for(size_t i=0;i<n;i+=2){int a=nib(h[i]),b=nib(h[i+1]);if(a<0||b<0||!(a*16+b))return -1;out[i/2]=(char)(a*16+b);}out[n/2]=0;return 0;
}
static void hex(const char *p,char *out){static const char h[]="0123456789abcdef";while(*p){unsigned char c=*p++;*out++=h[c>>4];*out++=h[c&15];}*out=0;}
static int exists(const char *p){struct stat st;
#ifdef GEKKO
    return !stat(p,&st);
#else
    return !lstat(p,&st);
#endif
}
/* FAT has no symlinks. The POSIX simulator additionally rejects all symlinks.
   Configured volume roots must be trusted directories, not user input. */
static int resolve(const char *h,char *out,int mutate){
    char p[CAP],walk[CAP];if(decode(h,p))return -1;
    int r=!strncmp(p,"/sd",3)&&(p[3]==0||p[3]=='/')?0:!strncmp(p,"/usb",4)&&(p[4]==0||p[4]=='/')?1:-1;
    if(r<0)return -1;
    char *tail=p+(r?4:3);
    if(strstr(tail,"//"))return -1;
    if(mutate&&(!*tail||!strcmp(tail,"/")))return -1;
    if(snprintf(out,CAP,"%s%s",roots[r],*tail?tail:"/")>=CAP)return -1;
    if(snprintf(walk,sizeof walk,"%s",roots[r])>=CAP)return -1;
    char *save=NULL;
    for(char *c=strtok_r(tail,"/",&save);c;c=strtok_r(NULL,"/",&save)){
        if(!strcmp(c,".")||!strcmp(c,"..")||strchr(c,':')||strchr(c,'\\')||strlen(c)>255)return -1;
        for(const unsigned char *v=(const unsigned char*)c;*v;v++)if(*v<32)return -1;
        size_t l=strlen(walk);if(l+strlen(c)+2>=CAP)return -1;
        walk[l]='/';strcpy(walk+l+1,c);
#ifndef GEKKO
        struct stat st;if(!lstat(walk,&st)&&S_ISLNK(st.st_mode))return -1;
#endif
    }
    /* The running homebrew and its update backups are managed only by INSTALL. */
    if(mutate){const char *protected_path=strstr(out,"/apps/hn-connect");
        if(protected_path&&(protected_path[16]==0||protected_path[16]=='/'))return -1;
        size_t root_len=strlen(roots[r]);
        if(!strcmp(out+root_len,"/apps")||!strcmp(out+root_len,"/apps/"))return -1;
    }
    return 0;
}
static int list_dir(int s,const char *path){
    DIR *d=opendir(path);if(!d){error(s,"Volume ou dossier indisponible");return 0;}
    size_t cap=4096,n=0;char *data=malloc(cap);struct dirent *e;int bad=!data;
    while(!bad&&(e=readdir(d))){
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,"..")||strstr(e->d_name,".hn-part"))continue;
        char full[CAP],encoded[1024],row[1200];struct stat st;
        if(strlen(e->d_name)>255||snprintf(full,sizeof full,"%s%s%s",path,path[strlen(path)-1]=='/'?"":"/",e->d_name)>=CAP||stat(full,&st))continue;
#ifndef GEKKO
        if(lstat(full,&st)||S_ISLNK(st.st_mode))continue;
#endif
        hex(e->d_name,encoded);
        int len=snprintf(row,sizeof row,"%c\t%llu\t%lld\t%s\n",S_ISDIR(st.st_mode)?'D':'F',(unsigned long long)st.st_size,(long long)st.st_mtime,encoded);
        if(n+(size_t)len>2*1024*1024){bad=1;break;}
        if(n+(size_t)len>cap){cap*=2;char *p=realloc(data,cap);if(!p){bad=1;break;}data=p;}
        memcpy(data+n,row,(size_t)len);n+=(size_t)len;
    }
    closedir(d);int fail=0;
    if(bad)error(s,"Dossier trop grand ou memoire insuffisante");else fail=reply(s,data,n);
    free(data);return fail;
}
static int download(int s,const char *path){
    struct stat st;FILE *f=NULL;
    if(stat(path,&st)||!S_ISREG(st.st_mode)||(f=fopen(path,"rb"))==NULL){error(s,"Fichier indisponible");return 0;}
    char h[80];snprintf(h,sizeof h,"OK %llu\n",(unsigned long long)st.st_size);
    int fail=tx(s,h,strlen(h));unsigned long long left=(unsigned long long)st.st_size;state=2;
    while(left&&!fail){size_t k=fread(transfer_buffer,1,left>CHUNK?CHUNK:(size_t)left,f);if(!k){fail=1;break;}fail=tx(s,transfer_buffer,k);left-=k;}
    fclose(f);state=1;return fail;
}
static int upload(int s,const char *path,const char *size_text){
    char *end;errno=0;unsigned long long size=strtoull(size_text,&end,10);
    if(!*size_text||*end||size_text[0]=='-'||errno||size>4294967295ULL){error(s,"Taille invalide (maximum FAT32 4 Gio moins 1)");return 0;}
    if(exists(path)){error(s,"La destination existe deja");return 0;}
    char temp[CAP];if(snprintf(temp,sizeof temp,"%s.hn-part",path)>=CAP){error(s,"Chemin trop long");return 0;}
    int fd=open(temp,O_WRONLY|O_CREAT|O_EXCL,0666);FILE *f=fd<0?NULL:fdopen(fd,"wb");
    if(!f){if(fd>=0){close(fd);remove(temp);}error(s,"Creation impossible");return 0;}
    if(reply(s,"",0)){fclose(f);remove(temp);return -1;}
    unsigned long long left=size;int fail=0;state=2;
    while(left){size_t k=left>CHUNK?CHUNK:(size_t)left;if(rx(s,transfer_buffer,k)||fwrite(transfer_buffer,1,k,f)!=k){fail=1;break;}left-=k;}
    if(fclose(f))fail=1;
    if(!fail&&(exists(path)||rename(temp,path)))fail=1;
    if(fail){remove(temp);state=1;return -1;}state=1;return reply(s,"",0);
}
static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static int valid_dol(const char *p,unsigned long size){
    FILE *f=fopen(p,"rb");if(!f)return 0;unsigned char h[256];size_t n=fread(h,1,sizeof h,f);fclose(f);
    if(n!=256)return 0;
    int entry_ok=0;uint32_t entry=be32(h+0xe0);
    for(int i=0;i<18;i++){
        uint32_t off=be32(h+i*4),addr=be32(h+0x48+i*4),len=be32(h+0x90+i*4);
        if(!len)continue;
        if(off<256||off>size||len>size-off||addr<0x80000000U||addr>=0x94000000U||len>0x94000000U-addr)return 0;
        if(i<7&&entry>=addr&&entry-addr<len)entry_ok=1;
    }
    return entry_ok;
}
/* INSTALL is a fixed SD target; never accepts a path or touches NAND.
   SHA-256 is checked independently by PC (HTTPS GitHub digest) and Wii. */
static int install(int s,const char *size_text,const char *digest){
    char *end;errno=0;unsigned long size=strtoul(size_text,&end,10);
    if(errno||!*size_text||*end||size<256||size>16*1024*1024||strlen(digest)!=64){error(s,"Mise a jour invalide");return 0;}
    for(int i=0;i<64;i++)if(nib(digest[i])<0){error(s,"Empreinte invalide");return 0;}
    char target[CAP],stage[CAP],backup[CAP];
    if(resolve("2f73642f617070732f686e2d636f6e6e6563742f626f6f742e646f6c",target,0)||
       snprintf(stage,CAP,"%s.next",target)>=CAP||snprintf(backup,CAP,"%s.bak",target)>=CAP){error(s,"Chemin trop long");return 0;}
    /* An interrupted previous install is recovered by the launcher before the server starts. */
    if(exists(stage)||exists(backup)){error(s,"Sauvegarde presente : valider ou restaurer sur Wii avec A ou B");return 0;}
    int fd=open(stage,O_WRONLY|O_CREAT|O_EXCL,0666);FILE *f=fd<0?NULL:fdopen(fd,"wb");
    if(!f){if(fd>=0)close(fd);error(s,"Installer HN Connect dans sd:/apps/hn-connect");return 0;}
    if(reply(s,"",0)){fclose(f);remove(stage);return -1;}
    hn_sha256 sha;hn_sha_init(&sha);unsigned long left=size;int fail=0;state=2;
    while(left){size_t k=left>CHUNK?CHUNK:left;if(rx(s,transfer_buffer,k)||fwrite(transfer_buffer,1,k,f)!=k){fail=1;break;}hn_sha_add(&sha,transfer_buffer,k);left-=(unsigned long)k;}
    if(fclose(f))fail=1;
    if(fail){remove(stage);state=1;return -1;}
    char actual[65];hn_sha_end(&sha,actual);
    if(strcmp(actual,digest)||!valid_dol(stage,size)){remove(stage);state=1;error(s,"Empreinte ou executable DOL invalide");return 0;}
    int had=exists(target);
    if(had&&rename(target,backup)){remove(stage);state=1;error(s,"Sauvegarde impossible");return 0;}
    if(rename(stage,target)){if(had)rename(backup,target);remove(stage);state=1;error(s,"Installation impossible");return 0;}
    state=3;return reply(s,"",0);
}
static void session(int s,const char *fixed_code){
    char cmd[CAP*3],a[CAP*2],b[CAP*2],path[CAP],dest[CAP];int authed=0,tries=0;
    while(!line(s,cmd,sizeof cmd)){
        if(!strncmp(cmd,"AUTH ",5)){
            char current[7];hn_pairing_code(current);const char *expected=fixed_code?fixed_code:current;
            if(strcmp(cmd+5,expected)){error(s,"Code invalide ou expire");sleep(1);if(++tries>=3)break;}
            else {authed=1;state=1;if(reply(s,"",0))break;}continue;
        }
        if(!authed){error(s,"Authentification requise");break;}
        if(!strcmp(cmd,"INFO")){const char *v="HNCONNECT 1 " HN_VERSION;if(reply(s,v,strlen(v)))break;continue;}
        a[0]=b[0]=0;char op[16],extra;
        int count=sscanf(cmd,"%15s %4095s %4095s %c",op,a,b,&extra);
        if(count<2||count>3){error(s,"Commande invalide");continue;}
        if(!strcmp(op,"INSTALL")){if(count!=3){error(s,"Arguments invalides");continue;}if(install(s,a,b))break;continue;}
        if(!strcmp(op,"LIST")&&!strcmp(a,"2f")){
            const char *v="D\t0\t0\t7364\nD\t0\t0\t757362\n";if(reply(s,v,strlen(v)))break;continue;
        }
        int mut=!strcmp(op,"PUT")||!strcmp(op,"MKDIR")||!strcmp(op,"DELETE")||!strcmp(op,"RENAME");
        if(resolve(a,path,mut)){error(s,"Chemin interdit");continue;}
        if(!strcmp(op,"LIST")){if(list_dir(s,path))break;}
        else if(!strcmp(op,"GET")){if(download(s,path))break;}
        else if(!strcmp(op,"PUT")){if(upload(s,path,b))break;}
        else if(!strcmp(op,"MKDIR")){if(mkdir(path,0777))error(s,"Creation impossible");else if(reply(s,"",0))break;}
        else if(!strcmp(op,"DELETE")){if(remove(path))error(s,"Suppression impossible (dossier non vide ?)");else if(reply(s,"",0))break;}
        else if(!strcmp(op,"RENAME")){
            if(resolve(b,dest,1)||exists(dest)||rename(path,dest))error(s,"Renommage impossible");else if(reply(s,"",0))break;
        }else error(s,"Commande inconnue");
    }
    if(state!=3)state=0;
}
int hn_serve(int port,const char *sd,const char *usb,const char *fixed_code){
    roots[0]=sd;roots[1]=usb;state=-2;
    int s=socket(AF_INET,SOCK_STREAM,0);
    if(s<0)return fail_server("Socket",s);
    struct sockaddr_in a;memset(&a,0,sizeof a);a.sin_family=AF_INET;a.sin_port=htons((unsigned short)port);a.sin_addr.s_addr=INADDR_ANY;
    int yes=1;setsockopt(s,SOL_SOCKET,SO_REUSEADDR,&yes,sizeof yes);
    int result=bind(s,(struct sockaddr*)&a,sizeof a);
    if(result<0){fail_server("Bind",result);closesocket(s);return -1;}
    result=listen(s,1);
    if(result<0){fail_server("Listen",result);closesocket(s);return -1;}
    state=0;
    for(;;){
        /* libogc net_accept rejects NULL address/length, unlike POSIX accept.
           IOS also requires an aligned output buffer for its IPC transfer. */
        struct sockaddr_in peer __attribute__((aligned(32)));
        memset(&peer,0,sizeof peer);socklen_t peer_length=sizeof peer;
        int c=accept(s,(struct sockaddr*)&peer,&peer_length);
        if(c<0){
#ifdef GEKKO
            int code=-c;
#else
            int code=errno;
#endif
            if(code==EINTR||code==EAGAIN||code==EWOULDBLOCK)continue;
            fail_server("Accept",c);break;
        }
        struct timeval timeout={60,0};
        setsockopt(c,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
        setsockopt(c,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout);
        session(c,fixed_code);closesocket(c);
    }
    closesocket(s);return -1;
}
