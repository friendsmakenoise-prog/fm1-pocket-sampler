#include "bbav_bbx1_abc.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define MEM 0x93000u
static uint8_t mem[MEM],valid[3];static uint32_t erases,programs;
static int rd(void*ctx,uint32_t o,uint8_t*d,uint32_t n){(void)ctx;if(o>MEM||n>MEM-o)return -1;memcpy(d,mem+o,n);return 0;}
static int er(void*ctx,uint32_t o){(void)ctx;if((o&4095u)||o>MEM-4096u)return -1;memset(mem+o,255,4096);erases++;return 0;}
static int wr(void*ctx,uint32_t o,const uint8_t*d,uint32_t n){uint32_t i;(void)ctx;if(o>MEM||n>MEM-o)return -1;for(i=0;i<n;i++){if((mem[o+i]&d[i])!=d[i])return -1;mem[o+i]&=d[i];}programs++;return 0;}
static void invalid(void*ctx,uint8_t slot){(void)ctx;valid[slot]=0;}
static void vld(void*ctx,uint8_t slot){(void)ctx;valid[slot]=1;}
static bbau_io io={0,rd,er,wr,invalid,vld,1,0};static bbav_bbx1 state={0};static bba_reply reply;
static int checks;
#define TEST(c) do{if(!(c)){fprintf(stderr,"FAIL at line %d: %s\n",__LINE__,#c);exit(1);}checks++;}while(0)
static uint8_t body[76];
static uint32_t mk(uint8_t op,uint8_t slot,uint16_t nonce,uint16_t index,const uint8_t *data,uint8_t count){
 uint32_t n=12u+(uint32_t)count*2u,i,sum=0;
 TEST(count<=32u);memset(body,0,sizeof body);
 body[0]=0x7d;body[1]=0x42;body[2]=0x42;body[3]=0x02;body[4]=op;
 body[5]=(uint8_t)(nonce&127u);body[6]=(uint8_t)(nonce>>7u);
 body[7]=slot;body[8]=(uint8_t)(index&127u);body[9]=(uint8_t)(index>>7u);body[10]=count;
 for(i=0;i<count;i++){body[11u+2u*i]=data[i]>>4;body[12u+2u*i]=data[i]&15u;}
 for(i=0;i<n-1u;i++)sum+=body[i];
 body[n-1u]=(uint8_t)((127u-(sum&127u))&127u);
 return n;
}
static uint32_t init(uint8_t *p,uint8_t slot){uint32_t i;for(i=0;i<BBA_AUDIO;i++)p[i]=(uint8_t)(i*13u+slot*51u);return bbau_crc32(0,p,BBA_AUDIO);}
static void send_begin(uint8_t slot,const uint8_t *d,uint32_t crc,uint16_t nonce,int backup,int anyway,uint8_t expect){
 uint8_t b[27]={0};uint32_t n;
 b[0]=(uint8_t)(BBA_AUDIO);b[1]=(uint8_t)(BBA_AUDIO>>8u);b[2]=(uint8_t)(BBA_AUDIO>>16u);b[3]=(uint8_t)(BBA_AUDIO>>24u);
 b[4]=(uint8_t)crc;b[5]=(uint8_t)(crc>>8u);b[6]=(uint8_t)(crc>>16u);b[7]=(uint8_t)(crc>>24u);
 b[24]=(uint8_t)BBA_SAMPLE_RATE;b[25]=(uint8_t)(BBA_SAMPLE_RATE>>8u);b[26]=BBA_CODEC_ULAW;
 (void)d;n=mk(0x11u,slot,nonce,0u,b,27u);
 TEST(bbav_bbx1_receive(&state,&io,body,n,100u,1,1,backup,anyway,&reply)==1);
 TEST(reply.status==expect);
}
int main(void){
 uint8_t *a=malloc(BBA_AUDIO),*b=malloc(BBA_AUDIO),*c=malloc(BBA_AUDIO);
 uint8_t originals[3][16];uint8_t *sample[3]={a,b,c};uint32_t crc[3],s,i,n;
 TEST(a&&b&&c);memset(mem,255,sizeof mem);
 for(s=0;s<3u;s++)crc[s]=init(sample[s],(uint8_t)s);
 send_begin(1,b,crc[1],71u,1,0,BBA_R_LOCKED);
 TEST(erases==0u&&programs==0u&&valid[1]==0u);
 io.write_authorised=1u;
 send_begin(1,b,crc[1],71u,0,0,BBA_R_LOCKED);TEST(erases==0u);
 send_begin(0,a,crc[0],71u,1,0,BBA_R_ACCEPT);
 TEST(erases==19u&&valid[0]==0u);
 for(s=0;s<3u;s++){
  if(s!=0u){send_begin((uint8_t)s,sample[s],crc[s],(uint16_t)(71u+s),1,0,BBA_R_ACCEPT);}
  for(i=0;i<BBA_AUDIO/32u;i++){
   n=mk(0x12u,(uint8_t)s,(uint16_t)(71u+s),(uint16_t)i,sample[s]+i*32u,32u);
   if(i==0u){
    TEST(bbav_bbx1_receive(&state,&io,body,n,102u,1,1,1,0,&reply)==1&&reply.status==BBA_R_ACCEPT);
    if(s==0u){
     /* Same session nonce but different slot is not accepted. */
     body[7]=1u;TEST(bbav_bbx1_receive(&state,&io,body,n,103u,1,1,1,0,&reply)==1&&reply.status==BBA_R_BAD);
     body[7]=0u;
    }
   }else TEST(bbav_bbx1_receive(&state,&io,body,n,102u,1,1,1,0,&reply)==1&&reply.status==BBA_R_ACCEPT);
  }
  n=mk(0x13u,(uint8_t)s,(uint16_t)(71u+s),0u,0,0);
  TEST(bbav_bbx1_receive(&state,&io,body,n,102u,1,1,1,0,&reply)==1&&reply.status==BBA_R_VERIFIED);
  n=mk(0x14u,(uint8_t)s,(uint16_t)(71u+s),0u,0,0);
  TEST(bbav_bbx1_receive(&state,&io,body,n,102u,1,1,1,0,&reply)==1&&reply.status==BBA_R_VERIFIED);
  TEST(valid[s]&&bbau_validate(&io,(uint8_t)s)==BBAU_OK);
  memcpy(originals[s],mem+bbau_base((uint8_t)s)+BBA_HEADER,16u);
 }
 TEST(erases==57u&&programs>0u);
 for(s=0u;s<3u;s++)TEST(memcmp(originals[s],mem+bbau_base((uint8_t)s)+BBA_HEADER,16u)==0);
 /* An aborted B upload cannot damage A/C and cannot replay old B. */
 send_begin(1,b,crc[1],86u,0,1,BBA_R_ACCEPT);
 TEST(valid[1]==0&&valid[0]&&valid[2]);
 n=mk(0x15u,1u,86u,0u,0,0);
 TEST(bbav_bbx1_receive(&state,&io,body,n,100u,1,1,0,1,&reply)==1&&reply.status==BBA_R_ACCEPT);
 TEST(bbau_validate(&io,1u)!=BBAU_OK&&valid[1]==0);
 TEST(bbau_validate(&io,0u)==BBAU_OK&&bbau_validate(&io,2u)==BBAU_OK);
 /* Future invalid slot requests must not start NOR transactions. */
 n=mk(0x11u,3u,99u,0u,(const uint8_t[27]){0},27u);
 TEST(bbav_bbx1_receive(&state,&io,body,n,100u,1,1,1,0,&reply)==1&&reply.status==BBA_R_BAD);
 printf("STAGE AV BBX1 3-SLOT PROTOCOL: %d assertions PASS; %u erased sectors; HOST ONLY\n",checks,erases);
 free(a);free(b);free(c);return 0;
}
