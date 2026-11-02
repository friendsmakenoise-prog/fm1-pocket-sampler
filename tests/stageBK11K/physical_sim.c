/* BK11K physical *address* mock. No hardware, only a RAM array at D9000. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bk11k_wire.h"
static uint8_t nor[8192];static unsigned erases,programs,invalidations;
static int readback(void*c,uint32_t a,uint8_t*d,uint32_t n){
 (void)c;if(a<0xD9000u||a-0xD9000u>8192u||n>8192u-(a-0xD9000u))return -1;
 memcpy(d,nor+(a-0xD9000u),n);return 0;
}
static int erase(void*c,uint32_t a){(void)c;
 if(a!=0xD9000u&&a!=0xDA000u)return -1;
 memset(nor+(a-0xD9000u),0xff,4096);erases++;return 0;}
static int program(void*c,uint32_t a,const uint8_t*d,uint32_t n){unsigned i;(void)c;
 if(n!=256||a<0xD9000u||a-0xD9000u>8192u||n>8192u-(a-0xD9000u))return -1;
 for(i=0;i<n;i++)if((nor[a-0xD9000u+i]&d[i])!=d[i])return -1;
 for(i=0;i<n;i++){nor[a-0xD9000u+i]&=d[i];}
 programs++;return 0;}
static int unmount(void*c){(void)c;invalidations++;return 0;}
static unsigned hexdecode(const char*s,uint8_t*out,unsigned cap){unsigned n=0;
 while(s[0]&&s[0]!='\n'&&s[0]!='\r'){
 unsigned a,b;if(n>=cap||sscanf(s,"%1x%1x",&a,&b)!=2)return 0;
 out[n++]=(uint8_t)(a*16+b);s+=2;
 }return n;}
int main(int argc,char**argv){char input[190];uint8_t request[BK11J_MAX_RX],reply[BK11J_MAX_TX];
 bk11j_receiver r={0};bk11i_flash f={0,0xD9000u,nor,readback,erase,program,unmount,1};
 bk11j_permission perm={1,1,1,1};(void)argc;(void)argv;memset(nor,0xff,sizeof nor);
 while(fgets(input,sizeof input,stdin)){
 unsigned n,i;size_t len;bk11j_reply ack;
 if(!strncmp(input,"QUIT",4))return (erases==2&&programs==32&&invalidations==1)?0:13;
 n=hexdecode(input,request,sizeof request);
 if(!n||bk11j_receive(&r,&f,&perm,request,n,&ack)!=1)return 2;
 len=bk11j_encode_reply(&ack,reply,sizeof reply);if(!len)return 3;
 for(i=0;i<len;i++){printf("%02x",reply[i]);}
 putchar('\n');fflush(stdout);
 }return 4;}
