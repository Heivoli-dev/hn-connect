#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include "../wii/source/server.h"
int main(int argc,char **argv){if(argc!=5){fprintf(stderr,"Usage: simulator SD_ROOT USB_ROOT PORT CODE\n");return 2;}signal(SIGPIPE,SIG_IGN);return hn_serve(atoi(argv[3]),argv[1],argv[2],argv[4]);}
