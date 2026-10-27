/* Converts authenticated BBP1 <-> BBP2 on host; never talks to a device.
 * Usage: bbp2_filetool pack | unpack | best ; stdin bytes -> stdout bytes.
 * Errors produce no output, only stderr, with nonzero exit code. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "bbp2_compact.h"
int main(int argc,char**argv){uint8_t source[8192],target[8192];size_t n=0,m=0;int c,rc;
 if(argc!=2||(strcmp(argv[1],"pack")&&strcmp(argv[1],"unpack")&&strcmp(argv[1],"best"))){
  fprintf(stderr,"usage: bbp2_filetool pack|unpack|best\n");return 2;}
 while((c=getchar())!=EOF){if(n>=sizeof(source)){fprintf(stderr,"input too big\n");return 2;}source[n++]=(uint8_t)c;}
 if(!strcmp(argv[1],"pack"))rc=bbp2_encode(source,n,target,sizeof(target),&m);
 else if(!strcmp(argv[1],"best"))rc=bbp2_best(source,n,target,sizeof(target),&m);
 else rc=bbp2_restore(source,n,target,sizeof(target),&m,0);
 if(rc!=BBP2_OK){fprintf(stderr,"BBP2 refused record: %d\n",rc);return 3;}
 if(fwrite(target,1,m,stdout)!=m){fprintf(stderr,"write error\n");return 4;}
 return 0;
}
