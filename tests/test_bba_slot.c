#include "bba_slot.h"
#include "bba_bbx1.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static uint8_t flash[BBA_SLOT_END+4096];
static unsigned erase_count,program_count;static unsigned inject_prog_fail;
static int read_mock(void*c,uint32_t off,uint8_t*d,uint32_t n){(void)c;if((uint64_t)off+n>sizeof(flash))return -1;memcpy(d,flash+off,n);return 0;}
static int erase_mock(void*c,uint32_t off){(void)c;if(off<BBA_SLOT_A||off+BBA_SECTOR>BBA_SLOT_END||off%BBA_SECTOR)return -1;memset(flash+off,255,BBA_SECTOR);erase_count++;return 0;}
static int program_mock(void*c,uint32_t off,const uint8_t*p,uint32_t n){uint32_t j;(void)c;if(inject_prog_fail && ++program_count==inject_prog_fail)return -1;if(off<BBA_SLOT_A||off+n>BBA_SLOT_END||!n||n>256||(off&255u)+n>256)return -1;for(j=0;j<n;j++)if((flash[off+j]&p[j])!=p[j])return -2;for(j=0;j<n;j++)flash[off+j]&=p[j];return 0;}
static bba_flash io={0,read_mock,erase_mock,program_mock,0,0};
static uint8_t audio[BBA_AUDIO];
static void clear_flash(void){memset(flash,0xA5,sizeof(flash));memset(flash+BBA_SLOT_A,255,BBA_SLOT_END-BBA_SLOT_A);erase_count=program_count=0;inject_prog_fail=0;}
static void input(void){uint32_t i;for(i=0;i<BBA_AUDIO;i++)audio[i]=(uint8_t)((i*137u+i/13u)&255u);}
static void push_all(bba_upload*u){uint32_t i;for(i=0;i<BBA_AUDIO;i+=32u)assert(bba_chunk(u,audio+i,32u)==BBA_OK);}
static unsigned bbx_frame(uint8_t*p,unsigned op,unsigned nonce,unsigned index,const uint8_t*d,unsigned count){
 unsigned i,sum=0,n=12u+2u*count;
 assert(count<=32u);
 p[0]=0x7d;p[1]=0x42;p[2]=0x42;p[3]=0x02;
 p[4]=(uint8_t)op;p[5]=(uint8_t)(nonce&127u);p[6]=(uint8_t)(nonce>>7u);
 p[7]=0;p[8]=(uint8_t)(index&127u);p[9]=(uint8_t)(index>>7u);p[10]=(uint8_t)count;
 for(i=0;i<count;i++){p[11u+i*2u]=(uint8_t)(d[i]>>4);p[12u+i*2u]=(uint8_t)(d[i]&15u);}
 for(i=0;i<n-1u;i++){sum+=p[i];}
 p[n-1u]=(uint8_t)((127u-(sum&127u))&127u);
 return n;
}
static void bbx_test(uint32_t crc){
 bba_bbx1 b={0};bba_reply a;uint8_t p[76],h[27]={0};uint32_t j,n;
 h[0]=(uint8_t)BBA_AUDIO;h[1]=(uint8_t)(BBA_AUDIO>>8);h[2]=(uint8_t)(BBA_AUDIO>>16);h[3]=(uint8_t)(BBA_AUDIO>>24);
 h[4]=(uint8_t)crc;h[5]=(uint8_t)(crc>>8);h[6]=(uint8_t)(crc>>16);h[7]=(uint8_t)(crc>>24);
 h[24]=(uint8_t)BBA_SAMPLE_RATE;h[25]=(uint8_t)(BBA_SAMPLE_RATE>>8);h[26]=BBA_CODEC_ULAW;
 clear_flash();
 n=bbx_frame(p,0x11,123,0,h,27);assert(bba_bbx1_receive(&b,&io,p,n,1,1,1,0,&a)==1&&a.status==BBA_R_LOCKED);
 assert(bba_bbx1_receive(&b,&io,p,n,1,1,1,1,&a)==1&&a.status==BBA_R_ACCEPT);
 n=bbx_frame(p,0x12,123,1,audio,32);assert(bba_bbx1_receive(&b,&io,p,n,1,1,1,1,&a)==1&&a.status==BBA_R_ORDER);
 for(j=0;j<BBA_AUDIO;j+=32u){n=bbx_frame(p,0x12,123,j/32u,audio+j,32);
  assert(bba_bbx1_receive(&b,&io,p,n,2+j/32u,1,1,1,&a)==1&&a.status==BBA_R_ACCEPT);}
 n=bbx_frame(p,0x13,123,0,0,0);assert(bba_bbx1_receive(&b,&io,p,n,2403,1,1,1,&a)==1&&a.status==BBA_R_VERIFIED);
 n=bbx_frame(p,0x14,123,0,0,0);assert(bba_bbx1_receive(&b,&io,p,n,2404,1,1,1,&a)==1&&a.status==BBA_R_VERIFIED);
 assert(bba_validate(&io,0,0)==BBA_OK);
}
int main(void){bba_upload u={0};uint32_t crc,len=0,sig=0,i;int rc;
 input();crc=bba_crc32(0u,audio,BBA_AUDIO);clear_flash();
 assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_LOCKED);
 io.owned_by_bboy=1;assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_LOCKED);
 io.write_authorised=1;
 assert(bba_begin(&u,&io,BBA_AUDIO-1,crc,1,1,1)==BBA_INVALID);
 assert(bba_begin(&u,&io,BBA_AUDIO,crc,0,1,1)==BBA_LOCKED);
 assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,0,1)==BBA_LOCKED);
 assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,0)==BBA_LOCKED);
 assert(bba_validate(&io,0,0)==BBA_INVALID);
 assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_OK);
 assert(erase_count==19);
 assert(bba_chunk(&u,audio,33)==BBA_ORDER);
 assert(bba_chunk(&u,audio,32)==BBA_OK);
 assert(bba_finish(&u)==BBA_ORDER);
 assert(bba_validate(&io,0,0)==BBA_INVALID); /* power loss: no commit */
 clear_flash();assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_OK);
 push_all(&u);assert(bba_finish(&u)==BBA_OK);
 assert(bba_validate(&io,&len,&sig)==BBA_OK&&len==BBA_AUDIO&&sig==crc);
 assert(memcmp(flash+BBA_SLOT_A+BBA_HEADER,audio,BBA_AUDIO)==0);
 assert(flash[BBA_SLOT_END-1]==audio[BBA_AUDIO-1]);
 assert(flash[BBA_SLOT_END]==0xA5);assert(flash[BBA_SLOT_A-1]==0xA5);
 /* Invalid upload cannot commit; previous audio may be destroyed. */
 assert(bba_begin(&u,&io,BBA_AUDIO,crc^1u,1,1,1)==BBA_OK);
 push_all(&u);assert(bba_finish(&u)==BBA_CRCFAIL);
 assert(bba_validate(&io,0,0)==BBA_INVALID);
 clear_flash();assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_OK);
 for(i=0;i<32*8;i+=32)assert(bba_chunk(&u,audio+i,32)==BBA_OK);
 bba_abort(&u);assert(bba_validate(&io,0,0)==BBA_INVALID);
 clear_flash();assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_OK);
 push_all(&u);assert(bba_finish(&u)==BBA_OK);
 flash[BBA_SLOT_A+BBA_HEADER+3]^=1u;
 assert(bba_validate(&io,0,0)==BBA_CRCFAIL);
 clear_flash();assert(bba_begin(&u,&io,BBA_AUDIO,crc,1,1,1)==BBA_OK);
 program_count=0;inject_prog_fail=2;
 for(i=0;i<17*32;i+=32){rc=bba_chunk(&u,audio+i,32);if(rc!=BBA_OK)break;}
 assert(rc==BBA_IOERR&&bba_validate(&io,0,0)==BBA_INVALID);
 bbx_test(crc);
 puts("STAGE AM ONE INTEGRATED HOST TEST: PASS (lock, ownership, geometry, erase, commit, CRC, interruption, bounds, failed NOR program)");
 return 0;}
