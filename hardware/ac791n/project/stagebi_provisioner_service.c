/* SPDX-License-Identifier: GPL-3.0-only
 * Stage BI: TEMPORARY factory-playback-preserving BBX2 NOR provisioner.
 * This file is included in the original working FM793/804 single translation
 * unit, after stage AZ's receipt service and before Stage BE journal C.
 * FM804's playback, on-device SAVE/LOAD, USB BBX1, OTA and boot are unchanged.
 * Initial provision ONLY: require all 19 physical sectors completely erased,
 * HOME + SELECT held for BEGIN, and idle transport. No arbitrary addresses.
 * The user sample is not yet played; this stage proves physical NOR write and
 * byte-exact readback without risking factory sound playback on first boot.
 */
#define rd stagebi_bf_rd
#define wr stagebi_bf_wr
#define er stagebi_bf_er
#define in_region stagebi_bf_in_region
#include "stagebf_onecopy.c"
#undef rd
#undef wr
#undef er
#undef in_region
#include "stagebg_wire.c"
#include "stagebe_project_journal.h"
#if BF_BASE != 0xA0000u || BF_END != 0xD9000u || BF_SLOT_BYTES != 77824u
#error "Stage BI one-copy ABC allocation differs from reviewed Stage BG"
#endif
#if BBU_BASE != 0x97000u || BBU_END != 0x9B000u
#error "Stage BI must preserve working FM804 project SAVE sectors"
#endif
static const char STAGEBI_MARKER[] __attribute__((used))=
 "STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED";
static bg_receiver stagebi_usb_receiver;
static int stagebi_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t flags;int rc;(void)ctx;
 if(!flash_ok||!dst||!n||n>256u||!FL_IN(off,n,BF_BASE,BF_END))return -1;
 flags=irq_save();rc=FL_FAR(fl_read_ram)(off,dst,n);irq_restore(flags);
 fm1_wdt_feed();return rc;
}
static RAMFN int stagebi_erase_ram(uint32_t off,uint32_t *elapsed){
 fl_saved_t s;int rc;
 if((off&4095u)||!FL_IN(off,4096u,BF_BASE,BF_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else {fl_cs(0);fl_tx(0x20);fl_addr(off);fl_cs(1);
  fl_inval(off,4096u);rc=fl_wait_ready(500000u,elapsed);}
 fl_exit(&s);return rc;
}
static RAMFN int stagebi_prog_ram(uint32_t off,const uint8_t *p,uint32_t n,uint32_t *elapsed){
 fl_saved_t s;uint32_t i;int rc;
 if(!p||!n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BF_BASE,BF_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else {fl_cs(0);fl_tx(0x02);fl_addr(off);
  for(i=0;i<n;i++)fl_tx(p[i]);
  fl_cs(1);fl_inval(off,n);rc=fl_wait_ready(10000u,elapsed);}
 fl_exit(&s);return rc;
}
static int stagebi_hal_erase(void *ctx,uint32_t off){
 uint32_t f,elapsed=0u;int rc;(void)ctx;
 if(!flash_ok||(off&4095u)||!FL_IN(off,4096u,BF_BASE,BF_END))return -1;
 f=irq_save();rc=FL_FAR(stagebi_erase_ram)(off,&elapsed);irq_restore(f);
 fm1_wdt_feed();return rc;
}
static int stagebi_hal_prog(void *ctx,uint32_t off,const uint8_t *p,uint32_t n){
 uint32_t f,elapsed=0u;int rc;(void)ctx;
 if(!flash_ok||!p||!n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BF_BASE,BF_END))return -1;
 f=irq_save();rc=FL_FAR(stagebi_prog_ram)(off,p,n,&elapsed);irq_restore(f);
 fm1_wdt_feed();return rc;
}
/* Factory arrays are the only playback source in this temporary build; no
 * user-sample pointer can be dereferenced by audio interrupt handlers. */
static void stagebi_no_playback_invalidation(void *ctx,uint8_t slot){
 (void)ctx;(void)slot;
}
static bf_store stagebi_store(void){
 bf_store s={0};s.read=stagebi_hal_read;s.erase4k=stagebi_hal_erase;
 s.program=stagebi_hal_prog;s.invalidate_playback=stagebi_no_playback_invalidation;
 s.write_enabled=flash_ok?1:0;return s;
}
/* Read each byte of the selected region before the FIRST physical erase.
 * Prior valid sample, interrupted sample, or foreign contents: all LOCKED.
 * No retries after an interrupted transfer until an independently designed
 * recovery mode exists. This preserves unknown OEM/user data by default. */
static int stagebi_slot_virgin(uint8_t slot){
 uint8_t chunk[256];uint32_t i,j,base;
 if(slot>=BF_SLOTS||!flash_ok)return 0;
 base=bf_address(slot);
 for(i=0;i<BF_SLOT_BYTES;i+=sizeof(chunk)){
  if(stagebi_hal_read(0,base+i,chunk,sizeof(chunk)))return 0;
  for(j=0;j<sizeof(chunk);j++)if(chunk[j]!=0xFFu)return 0;
 }
 return 1;
}
static __attribute__((noinline,used)) uint32_t stagebi_usb_service(void){
 const uint8_t *frame;uint32_t n;uint8_t response[BG_ACK_MAX];
 size_t len;bg_reply ack;bg_permission permission={0};bf_store store;
 if(!ota_frame_get(&frame,&n))return 0u;
 if(n<4u||frame[0]!=0x7Du||frame[1]!=0x42u||
    frame[2]!=0x42u||frame[3]!=0x03u)return 0u;
 store=stagebi_store();
 permission.idle=flash_ok&&!bb430_seq_running&&!bb40_preview.active&&
                 !fm1_in.notes&&bb40_audio_idle()&&bb71_snapshot_allowed(fm1_in.notes);
 if(n>=12u&&frame[4]==BG_BEGIN&&frame[7]<BF_SLOTS&&permission.idle){
  /* Two independent physical buttons must be held while Mac sends BEGIN.
   * SELECT by itself never enables sample writes. Release after BEGIN ACK. */
  uint32_t chord=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL);
  permission.device_confirmed=(bb430_page==BB430_PAGE_HOME)&&
                    ((fm1_in.buttons&chord)==chord);
  /* BG's new_project flag is used as virgin-sample-slot permission HERE,
   * not as a claim that the current musical song is empty. The production
   * hot-swap release will implement the separate project policy. */
  permission.new_project=stagebi_slot_virgin(frame[7]);
  permission.mac_confirmed=1; /* dedicated, explicit desktop provisioning action */
  permission.replace_anyway=1;/* owner authorises empty NOR slot only */
 }
 (void)bg_receive(&stagebi_usb_receiver,&store,&permission,frame,n,&ack);
 ota_frame_done();
 len=bg_wire_reply(&ack,response,sizeof(response));
 if(len)(void)ota_wire_send(response,(uint32_t)len);
 return 1u;
}
