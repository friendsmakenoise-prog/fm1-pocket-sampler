/* SPDX-License-Identifier: GPL-3.0-only
 * Stage BH: BBX2 protocol integration + bounded AC791N sample NOR HAL.
 * LINK ONLY. Flash writes and COMMIT are deliberately hard-locked until a
 * physical owner-approval UX and reversible provisioning path are available.
 * The on-device BBX1 0x02 receipt service and BBP1/2 SAVE remain unchanged.
 * Include at the original USB service implementation site after OTA helpers,
 * Stage AZ receipt service and Stage BE project flash adapter definitions.
 */
/* Stage BF and Stage BE are textually included in the FM-1 application.
 * Keep both engines unchanged by namespacing BF's private C helpers here.
 * The #undef list is essential: Stage BE's private helpers retain their
 * original names when its journal is included later in this same unit. */
#define in_region stagebf_private_in_region
#define rd stagebf_private_rd
#define er stagebf_private_er
#define wr stagebf_private_wr
#include "stagebf_onecopy.c"
#undef wr
#undef er
#undef rd
#undef in_region
#include "stagebg_wire.c"
/* BBU_BASE/BBU_END are defined by the pinned FM-1_804 project journal.
 * This service is included before stagebe_project_journal.c in the app. */
#include "stagebe_project_journal.h"
#ifndef STAGEBH_ENABLE_PHYSICAL_WRITES
#define STAGEBH_ENABLE_PHYSICAL_WRITES 0
#endif
#if STAGEBH_ENABLE_PHYSICAL_WRITES != 0
#error "STOP: Stage BH is LINK ONLY. A separate provisioning firmware approval is required."
#endif
#if BF_BASE != 0xA0000u || BF_END != 0xD9000u || BF_SLOT_BYTES != 77824u
#error "STOP: A/B/C one-copy region changed; re-audit physical flash ownership."
#endif
#if BBU_BASE != 0x97000u || BBU_END != 0x9B000u
#error "STOP: verified FM-1_804 project SAVE storage changed."
#endif
static const char STAGEBH_MARKER[] __attribute__((used)) = "STAGEBH-BBX2-ABC-HAL-LINK-ONLY-WRITES-LOCKED";
static bg_receiver stagebh_usb_receiver;
/* fl_read_ram is the pinned Sloop HAL fast-read implementation. It executes
 * in RAM while SFC/XIP is off, and is called via FL_FAR with interrupts off.
 * READ never exceeds 256 bytes and always stays within the one-copy audio
 * region. It is not a write/erase approval or a claim of plain-XIP success. */
static int stagebh_flash_read(void *context,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t flags;int rc;(void)context;
 if(!flash_ok||!dst||!n||n>256u||!FL_IN(off,n,BF_BASE,BF_END))return -1;
 flags=irq_save();rc=FL_FAR(fl_read_ram)(off,dst,n);irq_restore(flags);
 fm1_wdt_feed();return rc;
}
/* Separate RAM-only NOR primitive, bounded a second time inside RAM before
 * XIP is switched off. Both these functions are unreachable by MIDI in this
 * LINK-ONLY build because stagebh_store.write_enabled is unconditionally 0. */
static RAMFN int stagebh_erase4k_ram(uint32_t off,uint32_t *elapsed){
 fl_saved_t saved;int rc;
 if((off&0xFFFu)||!FL_IN(off,4096u,BF_BASE,BF_END))return -1;
 if(fl_enter(&saved))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x20);fl_addr(off);fl_cs(1);
  fl_inval(off,4096u);rc=fl_wait_ready(500000u,elapsed);
 }
 fl_exit(&saved);return rc;
}
static RAMFN int stagebh_prog_ram(uint32_t off,const uint8_t *src,uint32_t n,uint32_t *elapsed){
 fl_saved_t saved;uint32_t i;int rc;
 if(!src||!n||n>256u||((off&255u)+n)>256u||
    !FL_IN(off,n,BF_BASE,BF_END))return -1;
 if(fl_enter(&saved))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x02);fl_addr(off);
  for(i=0u;i<n;i++)fl_tx(src[i]);
  fl_cs(1);fl_inval(off,n);rc=fl_wait_ready(10000u,elapsed);
 }
 fl_exit(&saved);return rc;
}
static int stagebh_flash_erase(void *context,uint32_t off){
 (void)context;(void)off;
 /* Stage BH never performs a NOR erase. Explicit fail-closed stub. */
 return -1;
}
static int stagebh_flash_program(void *context,uint32_t off,const uint8_t *bytes,uint32_t n){
 (void)context;(void)off;(void)bytes;(void)n;
 /* Stage BH never performs a NOR program. Explicit fail-closed stub. */
 return -1;
}
static void stagebh_invalidate_audio(void *context,uint8_t slot){
 (void)context;
 if(slot<BF_SLOTS)stagebf_slot_ready[slot]=0u;
}
static bf_store stagebh_store(void){
 bf_store result={0};
 result.context=0;
 result.read=stagebh_flash_read;
 result.erase4k=stagebh_flash_erase;
 result.program=stagebh_flash_program;
 result.invalidate_playback=stagebh_invalidate_audio;
 result.write_enabled=0; /* NOT derived from MIDI, buttons or runtime state */
 return result;
}
static __attribute__((noinline,used)) uint32_t stagebh_usb_service(void){
 const uint8_t *frame;uint32_t n;
 uint8_t response[BG_ACK_MAX];size_t response_len;
 bg_reply ack;bg_permission permissions={0};bf_store store;
 if(!ota_frame_get(&frame,&n))return 0u;
 if(n<4u||frame[0]!=0x7Du||frame[1]!=0x42u||
    frame[2]!=0x42u||frame[3]!=0x03u)return 0u;
 /* New BBX2 namespace. Stage AZ's old 0x02 service receives ONLY 0x02. */
 store=stagebh_store();
 permissions.idle=!bb430_seq_running&&!bb40_preview.active&&
                  !fm1_in.notes&&bb40_audio_idle()&&
                  bb71_snapshot_allowed(fm1_in.notes);
 permissions.new_project=0;       /* Unimplemented blank-project detection. */
 permissions.backup_verified=0;   /* Cannot be asserted by a MIDI frame. */
 permissions.replace_anyway=0;
 permissions.mac_confirmed=0;
 permissions.device_confirmed=0;  /* No physical approval gesture yet. */
 (void)bg_receive(&stagebh_usb_receiver,&store,&permissions,frame,n,&ack);
 ota_frame_done(); /* original frame pointer invalid after this point */
 response_len=bg_wire_reply(&ack,response,sizeof response);
 if(response_len)(void)ota_wire_send(response,(uint32_t)response_len);
 return 1u;
}
