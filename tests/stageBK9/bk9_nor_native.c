/* BK9 native tests run on the EXACT C fragment installed into FM808 source.
 * No firmware flashing, MIDI, NOR writes or macOS frameworks.
 */
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define FLASH_SIZE 0xD9000u
static uint8_t fake_flash[FLASH_SIZE];
static uint8_t fake_raw_bad;
static uint32_t flash_ok=1u;
static void fm1_wdt_feed(void){}
static uint32_t irq_save(void){return 0u;}
static void irq_restore(uint32_t flags){(void)flags;}
static int fl_read_ram(uint32_t off,uint8_t *buf,uint32_t n) {
 if(off>FLASH_SIZE||n>FLASH_SIZE-off)return -1;
 memcpy(buf,fake_flash+off,n);
 if(fake_raw_bad)buf[0]^=0x10u;
 return 0;
}
#define FL_FAR(fn) fn
#define FM1_XIP(off) ((uintptr_t)(fake_flash+(off)))
#include "stagebk9_nor_abc_playback.c"
static void put32(uint8_t*p,uint32_t v){
 p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);
}
static void make_slot(uint32_t slot){
 uint32_t base=BK9_BASE+slot*BK9_STRIDE;
 uint8_t *h=fake_flash+base,*audio=h+BK9_HEADER;
 uint32_t i;
 for(i=0;i<BK9_SIZE;i++)audio[i]=(uint8_t)((i*37u+slot*73u+(i>>7))&255u);
 memcpy(h,"BBF1",4u);
 put32(h+4,1u);put32(h+8,slot);put32(h+12,14400u);put32(h+16,BK9_SIZE);
 put32(h+20,bk9_crc32_xip(audio,BK9_SIZE));
 put32(h+24,bk9_crc32_xip(h+4,20u));
}
static int failures;
#define EXPECT(c,msg) do{if(!(c)){fprintf(stderr,"FAIL: %s\n",msg);failures++;}}while(0)
int main(void){
 uint32_t bo=BK9_BASE+BK9_STRIDE,co=BK9_BASE+2*BK9_STRIDE;
 memset(fake_flash,0xff,sizeof fake_flash);
 bk9_check_slots_before_audio();
 EXPECT(bk9_slot_ready[0]==0,"blank A silent");
 EXPECT(bk9_slot_ready[1]==0,"blank B silent");
 EXPECT(bk9_slot_ready[2]==0,"blank C silent");
 for(uint32_t i=0;i<3u;i++)make_slot(i);
 bk9_check_slots_before_audio();
 EXPECT(bk9_slot_ready[0]==1,"custom A accepted without old pinned CRC");
 EXPECT(bk9_slot_ready[1]==1,"custom B accepted");
 EXPECT(bk9_slot_ready[2]==1,"custom C accepted");
 fake_flash[bo+BK9_HEADER+100]^=0x20;
 EXPECT(bk9_validate_at_boot(1)==0,"B corrupt audio rejects");
 fake_flash[bo+BK9_HEADER+100]^=0x20;
 EXPECT(bk9_validate_at_boot(1)==1,"B restored accepts");
 fake_flash[co+8]=1;
 EXPECT(bk9_validate_at_boot(2)==0,"C wrong slot header rejects");
 fake_flash[co+8]=2;
 EXPECT(bk9_validate_at_boot(2)==1,"C restored accepts");
 fake_raw_bad=1;
 EXPECT(bk9_validate_at_boot(0)==0,"HAL/XIP mismatch rejects");
 fake_raw_bad=0;
 flash_ok=0;
 EXPECT(bk9_validate_at_boot(0)==0,"flash disconnected rejects");
 flash_ok=1;
 EXPECT(bk9_validate_at_boot(3)==0,"invalid slot rejects");
 EXPECT(bk9_raw_xip_match(1,bo-1u)==0,"cross-slot raw read rejected");
 /* Pinned BK8 A CRC no longer required; any accurately committed A works. */
 fake_flash[BK9_BASE+BK9_HEADER+40]^=3;
 put32(fake_flash+BK9_BASE+20u,
       bk9_crc32_xip(fake_flash+BK9_BASE+BK9_HEADER,BK9_SIZE));
 put32(fake_flash+BK9_BASE+24u,
       bk9_crc32_xip(fake_flash+BK9_BASE+4u,20u));
 EXPECT(bk9_validate_at_boot(0)==1,"changed correctly committed A accepted");
 EXPECT(bk9_crc32_xip(fake_flash+BK9_BASE+BK9_HEADER,BK9_SIZE)!=0xD807B786u,
        "new A CRC differs from old pin");
 if(failures)return 1;
 puts("PASS: 16 native BK9 NOR/XIP/CRC/empty-slot checks");return 0;
}
