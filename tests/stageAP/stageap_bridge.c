/* Stage AP: HOST-ONLY simulation of flash service and playback eligibility.
 * This is NOT a hardware adapter. No SFC, NOR or MIDI device I/O.
 * The playback gate here models a required future integration hook; it is NOT
 * yet present in the FM-1_794 review firmware.
 */
#include <stdint.h>
#include <string.h>
#include "bba_slot.h"
#include "bba_bbx1.h"
static uint8_t memory[BBA_SLOT_END-BBA_SLOT_A];
static uint8_t valid_audio;
static bba_flash io;
static bba_bbx1 service;
static uint32_t erase_count,program_count;
static int authorize;
static int fail_at_page;

static int read_flash(void *ctx,uint32_t off,uint8_t *out,uint32_t n){
 (void)ctx;
 if(off<BBA_SLOT_A||n>BBA_SLOT_END-off)return -1;
 memcpy(out,memory+(off-BBA_SLOT_A),n);return 0;
}
static int erase_flash(void *ctx,uint32_t off){
 (void)ctx;
 if(off<BBA_SLOT_A||off>=BBA_SLOT_END||(off% BBA_SECTOR)||
    BBA_SECTOR>BBA_SLOT_END-off)return -1;
 memset(memory+(off-BBA_SLOT_A),255,BBA_SECTOR);erase_count++;return 0;
}
static int program_flash(void *ctx,uint32_t off,const uint8_t *buf,uint32_t n){
 uint32_t i; (void)ctx;
 if(!buf||off<BBA_SLOT_A||off>=BBA_SLOT_END||n>BBA_SLOT_END-off||n>256||!n||
    (off&255u)+n>256u)return -1;
 program_count++;
 if(fail_at_page && (int)program_count==fail_at_page)return -1;
 for(i=0;i<n;i++)if((memory[off-BBA_SLOT_A+i]&buf[i])!=buf[i])return -1;
 for(i=0;i<n;i++)memory[off-BBA_SLOT_A+i]&=buf[i];
 return 0;
}
void ap_reset(void){
 memset(memory,255,sizeof memory);memset(&service,0,sizeof service);
 memset(&io,0,sizeof io);io.read=read_flash;io.erase4k=erase_flash;
 io.program=program_flash; valid_audio=0;erase_count=0;program_count=0;
 authorize=0;fail_at_page=0;
}
void ap_approve(int yes){
 /* HOST TEST ONLY: real firmware must never set these without hardware proof. */
 authorize=yes?1:0;io.owned_by_bboy=authorize;io.write_authorised=authorize;
}
void ap_fail_program(int page){fail_at_page=page;}
int ap_send(const uint8_t *p,uint32_t n,uint32_t ms,int idle,int blank,int backup,
            unsigned *status){
 bba_reply ack;int matched;uint8_t op;
 if(!p||n<5||!status)return -1;
 op=p[4];
 /* Simulated runtime hook: stop using the old audio before a destructive BEGIN.
  * Production firmware MUST implement a corresponding invalidation. */
 if(op==0x11u && authorize && idle && blank && backup)valid_audio=0;
 matched=bba_bbx1_receive(&service,&io,p,n,ms,idle,blank,backup,&ack);
 if(!matched)return 0;
 *status=ack.status;
 if(op==0x14u && ack.status==BBA_R_VERIFIED)
  valid_audio=(bba_validate(&io,0,0)==BBA_OK)?1:0;
 return 1;
}
int ap_valid(void){return bba_validate(&io,0,0);}
int ap_playable(void){return valid_audio;}
unsigned ap_erase_count(void){return erase_count;}
unsigned ap_program_count(void){return program_count;}
int ap_slot_read(uint32_t offset,uint8_t *out,uint32_t n){
 if(offset>=sizeof memory||n>sizeof memory-offset||!out)return -1;
 memcpy(out,memory+offset,n);return 0;
}
void ap_bitflip(uint32_t offset){if(offset<sizeof memory)memory[offset]^=1u;}
int ap_load_seed(const uint8_t *p,uint32_t n){
 if(!p||n!=sizeof memory)return -1;
 memcpy(memory,p,n);valid_audio=(bba_validate(&io,0,0)==BBA_OK)?1:0;
 return 0;
}
