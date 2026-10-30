/* Native host functional test of FM803 on-device USB BBX1 core. */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "stageaz_bbx_receipt_core.h"
#define T(c) do{checks++;if(!(c)){fprintf(stderr,"FAIL %s:%d %s\n",__FILE__,__LINE__,#c);exit(1);}}while(0)
static unsigned checks;
static uint32_t crc32(uint32_t crc,const uint8_t*p,uint32_t n){
 uint32_t i,j;crc=~crc;for(i=0;i<n;i++){crc^=p[i];for(j=0;j<8;j++)crc=(crc>>1)^((0u-(crc&1u))&0xEDB88320u);}return ~crc;
}
static int pkt(bbx_receipt_state*s,uint8_t op,uint8_t slot,uint16_t nonce,uint16_t index,
               const uint8_t*raw,uint8_t count,uint32_t ms,int idle,bbx_receipt_ack *reply){
 uint8_t p[76]={0};uint32_t i,n=12u+2u*count,sum=0;
 T(n<=sizeof p);p[0]=0x7du;p[1]=0x42u;p[2]=0x42u;p[3]=0x02u;
 p[4]=op;p[5]=(uint8_t)(nonce&127u);p[6]=(uint8_t)(nonce>>7u);
 p[7]=slot;p[8]=(uint8_t)(index&127u);p[9]=(uint8_t)(index>>7u);p[10]=count;
 for(i=0;i<count;i++){p[11+i*2]=raw[i]>>4;p[12+i*2]=raw[i]&15u;}
 for(i=0;i<n-1;i++)sum+=p[i];
 p[n-1]=(uint8_t)((127u-(sum&127u))&127u);
 return bbx_receipt_receive(s,p,n,ms,idle,reply);
}
int main(void){
 bbx_receipt_state st={0};bbx_receipt_ack a={0};uint8_t raw[76800],hdr[27]={0};
 uint32_t i,j,total,crc;int slot;
 for(slot=0;slot<3;slot++){
  memset(&st,0,sizeof st);
  for(i=0;i<sizeof raw;i++)raw[i]=(uint8_t)((i*7u+slot*31u+i/23u)&255u);
  crc=crc32(0,raw,sizeof raw);
  hdr[0]=0x00;hdr[1]=0x2c;hdr[2]=0x01;hdr[3]=0x00;
  hdr[4]=(uint8_t)crc;hdr[5]=(uint8_t)(crc>>8);hdr[6]=(uint8_t)(crc>>16);hdr[7]=(uint8_t)(crc>>24);
  hdr[24]=0x40;hdr[25]=0x38;hdr[26]=1u; /* 14,400Hz u-law */
  T(pkt(&st,0x10,slot,123,0,0,0,1,1,&a)==1);T(a.status==BBX_R_OK&&a.slot==slot);
  T(pkt(&st,0x11,slot,123,0,hdr,27,2,1,&a)==1);T(a.status==BBX_R_ACCEPT&&st.slot==slot);
  if(slot==1){
   T(pkt(&st,0x12,0,123,0,raw,32,3,1,&a)==1);
   T(a.status==BBX_R_SESSION&&st.offset==0); /* no A/B cross-session bleed */
  }
  total=0;
  for(i=0;i<2400;i++){
   T(pkt(&st,0x12,slot,123,(uint16_t)i,raw+i*32,32,5+i,1,&a)==1);
   T(a.status==BBX_R_ACCEPT&&a.slot==slot&&a.index==i);
   total+=32;
  }
  T(total==76800&&st.offset==76800);
  T(pkt(&st,0x13,slot,123,0,0,0,2410,1,&a)==1);
  T(a.status==BBX_R_VERIFIED&&st.verified==1);
  T(pkt(&st,0x14,slot,123,0,0,0,2411,1,&a)==1);
  T(a.status==BBX_R_LOCKED); /* no activation, no flash write */
  T(pkt(&st,0x15,slot,123,0,0,0,2412,1,&a)==1);
  T(a.status==BBX_R_ACCEPT&&st.active==0);
 }
 memset(&st,0,sizeof st);
 T(pkt(&st,0x10,3,1,0,0,0,100,1,&a)==1);
 T(a.status==BBX_R_BAD);
 T(pkt(&st,0x10,0,1,0,0,0,100,1,&a)==1);
 T(a.status==BBX_R_OK);
 for(j=0;j<3;j++)T(pkt(&st,0x14,j,1,0,0,0,102,1,&a)==1 &&a.status==BBX_R_LOCKED);
 puts("STAGE AZ: three authentic BBX1 slot transfers / order / CRC / cross-slot / hard activation lock PASS");
 printf("STAGE AZ HOST ASSERTIONS: %u PASS\n",checks);
 return 0;
}
