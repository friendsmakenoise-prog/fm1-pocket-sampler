/* HOST test runs production Stage AW CRC job and one-copy CRC on fake NOR.
 * Hardware SFC is NOT accessed. No erase/program operations exist here. */
#include "stageaw_crc_job.h"
#include "bbau_onecopy_tx.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LIMIT 0x93000u
static uint8_t flash[LIMIT];static uint32_t reads,max_read,fail_offset=0xffffffffu;
static unsigned checks;
#define T(x) do { if(!(x)){fprintf(stderr,"FAIL at %u: %s\n",(unsigned)__LINE__,#x);exit(2);}checks++;}while(0)
static void set32(uint8_t *p,uint32_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);}
static int rd(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 (void)ctx;
 if(n>max_read)max_read=n;
 reads++;
 if(off==fail_offset||off>=LIMIT||n>LIMIT-off)return -1;
 memcpy(dst,flash+off,n);return 0;
}
static uint32_t make(uint8_t slot){
 uint32_t i,base=bbau_base(slot),crc=0;
 uint8_t *p=flash+base+BBA_HEADER;
 for(i=0;i<BBA_AUDIO;i++)p[i]=(uint8_t)((i*13u+slot*97u+(i>>8))&255u);
 crc=bbau_crc32(0,p,BBA_AUDIO);
 set32(flash+base,BBA_MAGIC);set32(flash+base+4u,BBA_VERSION);
 set32(flash+base+8u,BBA_AUDIO);set32(flash+base+12u,crc);
 set32(flash+base+16u,BBA_SAMPLE_RATE);
 return crc;
}
static void finish(stageaw_crc_job *j){unsigned i=0;
 while(j->slot!=3u&&i<1000u){uint32_t before=reads;uint8_t prior=j->slot;
  (void)stageaw_crc_tick(j,rd,0);
  T(reads-before<=2u);T(j->slot>=prior);i++;
 }
 T(i<=903u);T(j->slot==3u);T(max_read<=256u);
}
int main(void){stageaw_crc_job j;uint32_t old;
 memset(flash,255,sizeof flash);
 make(0);make(1);make(2);
 stageaw_crc_reset(&j);T(j.slot==0u&&j.valid_mask==0u);
 finish(&j);T(j.valid_mask==7u&&j.failed_mask==0u);
 T(reads==903u); /* 900 audio pages, three slot headers */
 old=reads;
 (void)stageaw_crc_tick(&j,rd,0);T(reads==old);
 /* A corrupt B must not be marked playable; A and C remain valid. */
 flash[bbau_base(1)+BBA_HEADER+33u]^=0x80u;
 stageaw_crc_reset(&j);reads=0u;max_read=0u;finish(&j);
 T(j.valid_mask==5u&&j.failed_mask==2u);
 /* A corrupt metadata word skips exactly B; no unlimited CRC loop. */
 make(1);flash[bbau_base(1)]^=0x40u;
 stageaw_crc_reset(&j);reads=0u;max_read=0u;finish(&j);
 T(j.valid_mask==5u&&j.failed_mask==2u);T(reads==603u);
 /* Read error: never enables slot 2. */
 make(1);fail_offset=bbau_base(2)+BBA_HEADER+256u;
 stageaw_crc_reset(&j);reads=0u;max_read=0u;finish(&j);
 T(j.valid_mask==3u&&j.failed_mask==4u);
 fail_offset=0xffffffffu;
 /* Future authorisation path MUST clear eligibility synchronously. */
 stageaw_crc_invalidate(&j,0u);T(!(j.valid_mask&1u));
 stageaw_crc_committed(&j,0u);T(j.valid_mask&1u);
 stageaw_crc_invalidate(&j,1u);T(!(j.valid_mask&2u));
 stageaw_crc_committed(&j,1u);T(j.valid_mask&2u);
 T((j.valid_mask&7u)==3u);
 printf("STAGE AW CRC: %u assertions PASS; bounded reads <=256B; host simulated NOR only\n",checks);
 return 0;
}
