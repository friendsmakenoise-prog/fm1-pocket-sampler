/* SPDX-License-Identifier: GPL-3.0-only
 * Stage AC: BBX1 receive/CRC/ACK only. FORBIDS flash and sample writes.
 */
#include "stageaz_bbx_receipt_core.h"
static uint32_t bbx_u32(const uint8_t *p) {return (uint32_t)p[0]|(uint32_t)p[1]<<8u|(uint32_t)p[2]<<16u|(uint32_t)p[3]<<24u;}
static uint32_t bbx_crc(uint32_t crc,const uint8_t *p,uint32_t n){
 uint32_t i,j;crc=~crc;
 for(i=0;i<n;i++){crc^=p[i];for(j=0;j<8;j++)crc=(crc>>1u)^((0u-(crc&1u))&0xEDB88320u);}
 return ~crc;
}
static void bbx_reset(bbx_receipt_state *s){s->active=0u;s->verified=0u;s->offset=0u;s->crc=0u;}
int bbx_receipt_receive(bbx_receipt_state *s,const uint8_t *p,uint32_t n,
                        uint32_t ms,int idle,bbx_receipt_ack *a){
 uint32_t i,sum=0u,count=0u,index=0u;uint8_t op=0u,slot=0u;uint16_t nonce=0u;
 uint8_t data[32];int timedout=0;
 if(!s||!p||!a)return 0;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0;
 a->status=BBX_R_BAD;a->bytes=s->offset;a->op=0u;a->slot=0u;a->index=0u;a->nonce=0u;
 if(n>=11u){op=p[4];nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);slot=p[7];index=(uint32_t)p[8]|(uint32_t)p[9]<<7u;
  a->op=op;a->nonce=nonce;a->slot=slot;a->index=(uint16_t)index;count=p[10];}
 if(s->active&&(uint32_t)(ms-s->last_ms)>BBX_RECEIPT_TIMEOUT_MS){bbx_reset(s);timedout=1;}
 if(n<12u||n>BBX_RECEIPT_MAX_FRAME||slot>2u||count>32u||n!=12u+2u*count||
    (op<0x10u||op>0x15u)|| (op==0x11u&&count!=27u)||
    (op==0x12u&&count!=32u)||(op!=0x11u&&op!=0x12u&&count!=0u)||
    (op!=0x12u&&index!=0u&&op!=0x15u))return 1;
 for(i=0;i<n;i++){if(p[i]>=128u)return 1;sum+=p[i];}
 if((sum&127u)!=127u)return 1;
 for(i=0;i<count;i++){
  if(p[11u+i*2u]>15u||p[12u+i*2u]>15u)return 1;
  data[i]=(uint8_t)((p[11u+i*2u]<<4u)|p[12u+i*2u]);
 }
 if(op==0x10u){a->status=BBX_R_OK;return 1;} /* CAPS: receipt-only */
 if(op==0x15u){bbx_reset(s);a->status=BBX_R_ACCEPT;a->bytes=0u;return 1;}
 if(!idle){a->status=BBX_R_BUSY;return 1;}
 if(op==0x14u){a->status=BBX_R_LOCKED;return 1;} /* ACTIVATE permanently disabled */
 if(op==0x11u){
  /* A/B/C host-only receipt. This copies NO bytes into flash or musical state. */
  if(index||bbx_u32(data)!=BBX_RECEIPT_SAMPLE_BYTES||
     data[24]!=(14400u&255u)||data[25]!=(14400u>>8u)||data[26]!=1u)return 1;
  bbx_reset(s);s->nonce=nonce;s->expected_crc=bbx_u32(data+4u);s->last_ms=ms;
  s->active=1u;s->slot=slot;a->status=BBX_R_ACCEPT;a->bytes=0u;return 1;
 }
 if(!s->active||s->nonce!=nonce||s->slot!=slot){a->status=timedout?BBX_R_TIMEOUT:BBX_R_SESSION;return 1;}
 if(op==0x12u){
  if(s->verified||index!=s->offset/BBX_RECEIPT_CHUNK||
    s->offset>BBX_RECEIPT_SAMPLE_BYTES-BBX_RECEIPT_CHUNK){a->status=BBX_R_ORDER;return 1;}
  s->crc=bbx_crc(s->crc,data,count);s->offset+=count;s->last_ms=ms;
  a->status=BBX_R_ACCEPT;a->bytes=s->offset;return 1;
 }
 if(op==0x13u){
  if(s->offset!=BBX_RECEIPT_SAMPLE_BYTES||s->crc!=s->expected_crc){a->status=BBX_R_CRC;return 1;}
  s->verified=1u;s->last_ms=ms;a->status=BBX_R_VERIFIED;a->bytes=s->offset;return 1;
 }
 return 1;
}
