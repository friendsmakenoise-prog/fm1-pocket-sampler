/* Native test of the EXACT BK8 C file included in FM807 source.
   No hardware, flash driver, firmware or MIDI access. */
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define RAMFN
#define FLASH_SIZE 0xD9000u
static uint8_t fake_flash[FLASH_SIZE];
static uint8_t fake_raw_bad;
static uint32_t flash_ok=1u;
static void fm1_wdt_feed(void){}
static uint32_t irq_save(void){return 0u;}
static void irq_restore(uint32_t flags){(void)flags;}
static int fl_read_ram(uint32_t off,uint8_t *buf,uint32_t n) {
    if(off>FLASH_SIZE || n>FLASH_SIZE-off)return -1;
    memcpy(buf,fake_flash+off,n);
    if(fake_raw_bad)buf[0]^=0x10u;
    return 0;
}
#define FL_FAR(fn) fn
#define FM1_XIP(off) ((uintptr_t)(fake_flash+(off)))
#define bk8_fragment_include 1
#include "stagebk8_nor_abc_playback.c"

static void put32(uint8_t*p,uint32_t v) {
  p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);
}
static void make_slot(uint32_t slot) {
  uint32_t base=BK8_BASE+slot*BK8_STRIDE;
  uint8_t *h=fake_flash+base;
  uint8_t *audio=h+BK8_HEADER;
  uint32_t i,crc;
  for(i=0;i<BK8_SIZE;i++)audio[i]=(uint8_t)((i*37u+slot*73u+(i>>7))&255u);
  memcpy(h,"BBF1",4u);
  put32(h+4u,1u);put32(h+8u,slot);put32(h+12u,14400u);
  put32(h+16u,BK8_SIZE);
  crc=bk8_crc32_xip(audio,BK8_SIZE);
  put32(h+20u,crc);put32(h+24u,bk8_crc32_xip(h+4u,20u));
}
/* Create an artificial A fixture whose CRC matches the pinned value.
 * This tests the positive A route without exposing or duplicating the user's
 * private actual sample.  CRC32 is not a cryptographic identity claim. */
static void synth_pin_a_crc(void) {
  uint8_t *audio=fake_flash+BK8_BASE+BK8_HEADER;
  uint32_t saved=0u, effect[32],basis[32]={0},mask[32]={0};
  uint32_t bit,j,goal,choose=0;
  memset(audio+BK8_SIZE-4u,0,4u);
  saved=bk8_crc32_xip(audio,BK8_SIZE);
  for(bit=0u;bit<32u;bit++) {
    audio[BK8_SIZE-4u+bit/8u] ^= (uint8_t)(1u<<(bit%8u));
    effect[bit]=bk8_crc32_xip(audio,BK8_SIZE)^saved;
    audio[BK8_SIZE-4u+bit/8u] ^= (uint8_t)(1u<<(bit%8u));
  }
  for(bit=0u;bit<32u;bit++) {
    uint32_t v=effect[bit],coeff=(1u<<bit);
    for(j=32u;j-- >0u;) if(v&(1u<<j)) {
      if(basis[j]) {v^=basis[j];coeff^=mask[j];}
      else {basis[j]=v;mask[j]=coeff;break;}
    }
  }
  goal=saved^BK8_CRC_A;
  for(j=32u;j-- >0u;) if(goal&(1u<<j)) {
    if(!basis[j])return;
    goal^=basis[j];choose^=mask[j];
  }
  if(goal)return;
  for(bit=0u;bit<32u;bit++)if(choose&(1u<<bit))
    audio[BK8_SIZE-4u+bit/8u]^=(uint8_t)(1u<<(bit%8u));
  put32(fake_flash+BK8_BASE+20u,bk8_crc32_xip(audio,BK8_SIZE));
  put32(fake_flash+BK8_BASE+24u,
        bk8_crc32_xip(fake_flash+BK8_BASE+4u,20u));
}
static int failures;
#define EXPECT(c,msg) do{if(!(c)){fprintf(stderr,"FAIL: %s\n",msg);failures++;}}while(0)
int main(void) {
  uint32_t bo=BK8_BASE+BK8_STRIDE,co=BK8_BASE+2*BK8_STRIDE;
  memset(fake_flash,0xff,sizeof fake_flash);
  EXPECT(bk8_validate_at_boot(1u)==0u,"blank B rejects");
  EXPECT(bk8_validate_at_boot(2u)==0u,"blank C rejects");
  make_slot(1u);make_slot(2u);
  bk8_check_slots_before_audio();
  EXPECT(bk8_slot_ready[0u]==0u,"A blank falls back");
  EXPECT(bk8_slot_ready[1u]==1u,"B valid activates");
  EXPECT(bk8_slot_ready[2u]==1u,"C valid activates");
  fake_flash[bo+BK8_HEADER+100u]^=0x20;
  EXPECT(bk8_validate_at_boot(1u)==0u,"B corrupted payload rejects");
  fake_flash[bo+BK8_HEADER+100u]^=0x20;
  EXPECT(bk8_validate_at_boot(1u)==1u,"B restored accepts");
  fake_flash[co+8u]=1u;
  EXPECT(bk8_validate_at_boot(2u)==0u,"C wrong header slot rejects");
  fake_flash[co+8u]=2u;
  EXPECT(bk8_validate_at_boot(2u)==1u,"C restored accepts");
  fake_raw_bad=1u;
  EXPECT(bk8_validate_at_boot(1u)==0u,"HAL/XIP mismatch rejects");
  fake_raw_bad=0u;
  flash_ok=0u;
  EXPECT(bk8_validate_at_boot(1u)==0u,"JEDEC failure rejects");
  flash_ok=1u;
  EXPECT(bk8_validate_at_boot(3u)==0u,"slot out of range rejects");
  EXPECT(bk8_raw_xip_match(1u,bo-1u)==0u,"raw read cross-slot rejects");
  make_slot(0u);
  EXPECT(bk8_validate_at_boot(0u)==0u,"A different CRC rejects (pinned A)");
  synth_pin_a_crc();
  EXPECT(bk8_crc32_xip(fake_flash+BK8_BASE+BK8_HEADER,BK8_SIZE)==BK8_CRC_A,
         "native synthetic A fixture CRC pinned");
  EXPECT(bk8_validate_at_boot(0u)==1u,"A matching CRC accepts");
  bk8_check_slots_before_audio();
  EXPECT(bk8_slot_ready[0u]==1u,"A ready when valid");
  if(failures)return 1;
  puts("PASS: 15 native BK8 NOR/XIP/CRC/fallback checks");
  return 0;
}
