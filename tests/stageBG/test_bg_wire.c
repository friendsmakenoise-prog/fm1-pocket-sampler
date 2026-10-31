/* Stage BG host hardware simulator. NOT a test on the FM-1. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "stagebg_wire.h"
static uint8_t nor[BF_END-BF_BASE];
static unsigned erase_count,write_count,invalidations;
static uint8_t music[32] = {0xa7,0x54,0x42,0x31};
static int checked(uint32_t a,uint32_t n){return a>=BF_BASE&&a<=BF_END&&n<=BF_END-a;}
static int rd(void*c,uint32_t a,uint8_t*d,uint32_t n){(void)c;if(!checked(a,n))return -1;memcpy(d,nor+a-BF_BASE,n);return 0;}
static int er(void*c,uint32_t a){(void)c;if(!checked(a,4096)||a%4096)return -1;memset(nor+a-BF_BASE,0xff,4096);erase_count++;return 0;}
static int wr(void*c,uint32_t a,const uint8_t*d,uint32_t n){uint32_t i;(void)c;
 if(!checked(a,n)||n>256||(a%256)+n>256)return -1;
 for(i=0;i<n;i++)if((nor[a-BF_BASE+i]&d[i])!=d[i])return -1;
 for(i=0;i<n;i++)nor[a-BF_BASE+i]&=d[i];
 write_count++;return 0;}
static void invalidate(void*c,uint8_t slot){(void)c;assert(slot<3);invalidations++;}
static size_t packet(uint8_t*p,int op,int slot,uint16_t nonce,int index,const uint8_t*d,size_t nd){
 size_t i,n=12+2*nd;unsigned sum=0;
 assert(nd<=32);memset(p,0,n);p[0]=0x7d;p[1]=0x42;p[2]=0x42;p[3]=0x03;
 p[4]=(uint8_t)op;p[5]=(uint8_t)(nonce&127);p[6]=(uint8_t)(nonce>>7);p[7]=(uint8_t)slot;
 p[8]=(uint8_t)(index&127);p[9]=(uint8_t)(index>>7);p[10]=(uint8_t)nd;
 for(i=0;i<nd;i++){p[11+2*i]=d[i]>>4;p[12+2*i]=d[i]&15;}
 for(i=0;i<n-1;i++)sum+=p[i];
 p[n-1]=(uint8_t)((127-(sum&127))&127);return n;}
static int req(bg_receiver*r,bf_store*s,bg_permission*per,int op,int slot,int nonce,int idx,const uint8_t*d,size_t count,
 bg_reply *ack){uint8_t p[76],out[79];size_t n=packet(p,op,slot,(uint16_t)nonce,idx,d,count),got;
 assert(bg_receive(r,s,per,p,n,ack)==1);got=bg_wire_reply(ack,out,sizeof out);
 assert(got==(ack->with_audio?79u:15u));assert(out[0]==0xf0&&out[got-1]==0xf7);
 {unsigned sum=0;size_t i;for(i=1;i<got-1;i++)sum+=out[i];assert((sum&127u)==127u);}
 return ack->status;}
int main(void){
 bg_receiver r={0};bg_reply ack={0};
 bf_store s={0};bg_permission per={0};uint8_t samples[3][BF_AUDIO_BYTES];uint8_t begin[4],bad[32]={0};
 uint8_t saved[32];uint32_t crc;int sl,rc;unsigned i,before;
 memset(nor,0xff,sizeof nor);memcpy(saved,music,sizeof music);
 s.read=rd;s.erase4k=er;s.program=wr;s.invalidate_playback=invalidate;s.write_enabled=1;
 per.idle=1;per.new_project=1;per.mac_confirmed=1;per.replace_anyway=1;
 /* Existing 0x02 receipt packets MUST be ignored by new protocol. */
 {uint8_t p[76];size_t n=packet(p,BG_BEGIN,0,1,0,bad,4);p[3]=2;
  assert(bg_receive(&r,&s,&per,p,n,&ack)==0);assert(!erase_count);}
 for(sl=0;sl<3;sl++){
  for(i=0;i<BF_AUDIO_BYTES;i++)samples[sl][i]=(uint8_t)((sl*73+i*19+(i>>7))&255);
  crc=bf_crc32(0,samples[sl],BF_AUDIO_BYTES);
  begin[0]=crc&255;begin[1]=(crc>>8)&255;begin[2]=(crc>>16)&255;begin[3]=(crc>>24)&255;
  assert(req(&r,&s,&per,BG_CAPS,sl,100+sl,0,0,0,&ack)==BG_OK);
  /* Unconfirmed device authorization cannot erase anything. */
  per.device_confirmed=0;before=erase_count;rc=req(&r,&s,&per,BG_BEGIN,sl,100+sl,0,begin,4,&ack);
  if(rc!=BG_LOCKED)fprintf(stderr,"begin slot %d status %d, mode %u\n",sl,rc,r.mode);
  assert(rc==BG_LOCKED);
  assert(erase_count==before);
  per.device_confirmed=1;
  assert(req(&r,&s,&per,BG_BEGIN,sl,100+sl,0,begin,4,&ack)==BG_ACCEPT);
  for(i=0;i<BG_CHUNKS;i++){
   rc=req(&r,&s,&per,BG_DATA,sl,100+sl,i,samples[sl]+32*i,32,&ack);
   assert(rc==BG_ACCEPT);
   if(i==500){before=write_count;
    assert(req(&r,&s,&per,BG_DATA,sl,100+sl,i,samples[sl]+32*i,32,&ack)==BG_ACCEPT);
    assert(write_count==before);}
  }
  assert(req(&r,&s,&per,BG_VERIFY,sl,100+sl,0,0,0,&ack)==BG_VERIFIED);
  assert(req(&r,&s,&per,BG_COMMIT,sl,100+sl,0,0,0,&ack)==BG_VERIFIED);
  assert(req(&r,&s,&per,BG_COMMIT,sl,100+sl,0,0,0,&ack)==BG_VERIFIED);
  assert(bf_slot_valid(&s,sl,&crc)==1);
  assert(req(&r,&s,&per,BG_READ_BEGIN,sl,250+sl,0,0,0,&ack)==BG_ACCEPT);
  for(i=0;i<BG_CHUNKS;i++){
   assert(req(&r,&s,&per,BG_READ,sl,250+sl,i,0,0,&ack)==BG_ACCEPT);
   assert(ack.with_audio&&memcmp(ack.audio,samples[sl]+i*32,32)==0);
   if(i==123){assert(req(&r,&s,&per,BG_READ,sl,250+sl,i,0,0,&ack)==BG_ACCEPT);
    assert(memcmp(ack.audio,samples[sl]+i*32,32)==0);}
  }
  assert(req(&r,&s,&per,BG_READ_END,sl,250+sl,0,0,0,&ack)==BG_VERIFIED);
  assert(memcmp(music,saved,32)==0); /* musical RAM unchanged */
  printf("PASS StageBG simulated write/readback slot %c: 2400+2400 packets, 76800 bytes, CRC=%08x\n",'A'+sl,crc);
 }
 assert(invalidations==3);
 assert(bf_address(0)==0xA0000&&bf_address(1)==0xB3000&&bf_address(2)==0xC6000);
 assert(BF_END==0xD9000);puts("PASS project/sound region isolation and physical-confirm gate");
 /* One interrupted replacement must stay invalid; no permanent second copy. */
 crc=bf_crc32(0,samples[0],BF_AUDIO_BYTES);
 begin[0]=crc&255;begin[1]=(crc>>8)&255;begin[2]=(crc>>16)&255;begin[3]=(crc>>24)&255;
 assert(req(&r,&s,&per,BG_BEGIN,0,401,0,begin,4,&ack)==BG_ACCEPT);
 assert(req(&r,&s,&per,BG_DATA,0,401,0,samples[0],32,&ack)==BG_ACCEPT);
 assert(req(&r,&s,&per,BG_ABORT,0,401,0,0,0,&ack)==BG_ACCEPT);
 assert(bf_slot_valid(&s,0,&crc)==0);
 puts("PASS interrupted swap invalidates only A; previous sound cannot be falsely restored");
 return 0;
}
