#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "stagebf_onecopy.h"
static unsigned char mem[0xE0000];
static int invalidated[3],writes,erases;
static int read_f(void*c,uint32_t a,uint8_t*d,uint32_t n){(void)c;if(a<BF_BASE||a>BF_END||n>BF_END-a)return -1;memcpy(d,mem+a,n);return 0;}
static int erase_f(void*c,uint32_t a){(void)c;if(a<BF_BASE||a>=BF_END||(a%4096))return -1;memset(mem+a,255,4096);erases++;return 0;}
static int prog_f(void*c,uint32_t a,const uint8_t*d,uint32_t n){uint32_t i;(void)c;if(a<BF_BASE||a>=BF_END||n>BF_END-a||n>256||(a&255)+n>256)return -1;for(i=0;i<n;i++){if((mem[a+i]&d[i])!=d[i])return -1;mem[a+i]&=d[i];}writes++;return 0;}
static void invalidate_f(void*c,uint8_t slot){(void)c;invalidated[slot]++;}
static bf_store io={0,1,read_f,erase_f,prog_f,invalidate_f};
static uint8_t sound[BF_AUDIO_BYTES],other[BF_AUDIO_BYTES];
static void make_sound(unsigned seed){unsigned i;for(i=0;i<BF_AUDIO_BYTES;i++)sound[i]=(uint8_t)((i*17u+i/11u+seed*29u)&255u);}
static void upload(int slot,unsigned seed){bf_transaction t={0};bf_read_session rd={0};uint32_t crc;unsigned i;
 make_sound(seed);crc=bf_crc32(0,sound,sizeof sound);
 assert(bf_start(&t,&io,slot,42,crc,1,1,0,1,1)==BF_OK);
 assert(bf_slot_valid(&io,slot,0)==0);
 for(i=0;i<BF_AUDIO_BYTES/32u;i++)assert(bf_chunk(&t,42,(uint16_t)i,sound+32*i)==BF_OK);
 assert(bf_verify(&t,42)==BF_OK);
 assert(bf_slot_valid(&io,slot,0)==0);
 assert(bf_commit(&t,42)==BF_OK);
 assert(bf_slot_valid(&io,slot,0)==1);
 assert(memcmp(mem+bf_address(slot)+BF_HDR_BYTES,sound,76800)==0);
 assert(bf_readback_begin(&rd,&io,slot)==BF_OK);
 for(i=0;i<BF_AUDIO_BYTES/32u;i++){
  assert(bf_readback_chunk(&rd,(uint16_t)i,other)==BF_OK);
  assert(memcmp(sound+32u*i,other,32u)==0);
 }
 assert(bf_readback_finish(&rd)==BF_OK);
}
int main(void){bf_transaction t={0};uint8_t untouched[4096];unsigned i;
 memset(mem,255,sizeof mem);memset(mem+0x97000,0x4A,sizeof untouched);
 memcpy(untouched,mem+0x97000,sizeof untouched);
 assert(BF_END==0xD9000u);assert(BF_BASE>0x9AFFFu);
 assert(bf_address(0)==0xA0000 && bf_address(1)==0xB3000 && bf_address(2)==0xC6000);
 assert(bf_slot_valid(&io,0,0)==0);
 make_sound(1);
 assert(bf_start(&t,&io,0,42,bf_crc32(0,sound,sizeof sound),0,1,0,1,1)==BF_LOCKED);
 assert(bf_start(&t,&io,0,42,bf_crc32(0,sound,sizeof sound),1,0,0,1,1)==BF_LOCKED);
 assert(bf_start(&t,&io,0,42,bf_crc32(0,sound,sizeof sound),1,1,0,0,1)==BF_LOCKED);
 assert(bf_start(&t,&io,0,42,bf_crc32(0,sound,sizeof sound),1,1,0,1,0)==BF_LOCKED);
 upload(0,1);upload(1,2);upload(2,3);
 assert(invalidated[0]==1&&invalidated[1]==1&&invalidated[2]==1);
 assert(memcmp(untouched,mem+0x97000,sizeof untouched)==0);
 /* repeated overwrite consumes no extra flash; A becomes invalid at BEGIN */
 make_sound(4);
 assert(bf_start(&t,&io,0,43,bf_crc32(0,sound,sizeof sound),1,1,1,0,1)==BF_OK);
 assert(bf_slot_valid(&io,0,0)==0);
 for(i=0;i<201;i++)assert(bf_chunk(&t,43,i,sound+32u*i)==BF_OK);
 bf_cancel(&t);
 assert(bf_slot_valid(&io,0,0)==0); /* crash/interruption => no silent stale sound */
 assert(bf_slot_valid(&io,1,0)==1&&bf_slot_valid(&io,2,0)==1);
 upload(0,5);
 assert(bf_slot_valid(&io,1,0)==1&&bf_slot_valid(&io,2,0)==1);
 mem[bf_address(2)+BF_HDR_BYTES+50] ^= 3u;
 assert(bf_slot_valid(&io,2,0)==0); /* CRC detects raw sound damage */
 {bf_read_session rd={0};assert(bf_readback_begin(&rd,&io,2)==BF_NOT_READY);}
 assert(memcmp(untouched,mem+0x97000,sizeof untouched)==0);
 assert(invalidated[0]==3);
 printf("erases=%d writes=%d\n",erases,writes); assert(erases==3*19+2+19); /* 19 initial sectors each; interrupted erased just header; retry full */
 puts("PASS: single-copy ABC, repeated replacement, interrupted upload, neighbouring-slot isolation, project SAVE-sector isolation, CRC/header and explicit authorization");
 return 0;
}
