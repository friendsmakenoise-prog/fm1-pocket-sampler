/* Stage AX / FM-1_801: ONE A/B/C BBX1 receiver, ONE A/B/C transaction engine.
 * Review-only source. Destructive operations are compiled out, not merely
 * hidden behind an untrusted host-provided flag. No manufacturer-VM writes. */
#include "bbav_bbx1_abc.h"
#define STAGEAX_WRITE_GATE 0u
#if STAGEAX_WRITE_GATE != 0
#error "Stage AX NOR writer must remain physically disabled"
#endif
#if BBA_SLOT_END != 0x93000u || BBA_AUDIO != 76800u || BBA_HEADER != 1024u
#error "Stage AX unexpected one-copy phrase layout"
#endif
static bbau_io stageaw_storage;
static bbav_bbx1 stageaw_transfer;
static const char stageaw_marker[] __attribute__((used)) =
 "BBX1-ABC-STAGED-AX-801-WRITE-LOCKED";

/* The only actual flash IO permitted by the review bridge is bounded XIP.
 * Future NOR erase/program requires a separate, explicitly authorised and
 * independently tested adapter; packet contents never grant permission. */
static int stageaw_locked_erase(void *ctx,uint32_t off){(void)ctx;(void)off;return -1;}
static int stageaw_locked_program(void *ctx,uint32_t off,const uint8_t *p,uint32_t n){
 (void)ctx;(void)off;(void)p;(void)n;return -1;
}
static void stageaw_invalidate_playback(void *ctx,uint8_t slot){
 (void)ctx;
 stageaw_crc_invalidate(&stageaw_boot,slot);
 if(slot==0u)bba_a_valid=0u;
 else if(slot<=2u)bbau_bc_valid[slot-1u]=0u;
}
static void stageaw_validate_playback(void *ctx,uint8_t slot){
 (void)ctx;
 /* Called only AFTER readback/commit CRC succeeds in the shared engine. */
 stageaw_crc_committed(&stageaw_boot,slot);
 if(slot==0u)bba_a_valid=1u;
 else if(slot<=2u)bbau_bc_valid[slot-1u]=1u;
}
static void stageaw_set_permissions(void){
 stageaw_storage.ctx=0;
 stageaw_storage.read=stageaw_xip_read;
 stageaw_storage.erase4k=stageaw_locked_erase;
 stageaw_storage.program=stageaw_locked_program;
 stageaw_storage.invalidate_playback=stageaw_invalidate_playback;
 stageaw_storage.validate_playback=stageaw_validate_playback;
 stageaw_storage.owned_by_bboy=1u; /* candidate packaged slot; NOT device grant */
 stageaw_storage.write_authorised=0u; /* hard-locked regardless of USB packet */
}
static int stageaw_status_request(const uint8_t *p,uint32_t n,bba_reply *a){
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x16u||p[7]||p[8]||p[9]||p[10])return 0;
 for(i=0;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x16u;a->slot=0u;a->nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 a->index=bba_a_valid?1u:0u;
 a->status=bba_a_valid?BBA_R_VERIFIED:BBA_R_CRC;
 return 1;
}
static int stageaw_capability_request(const uint8_t *p,uint32_t n,bba_reply *a){
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x17u||p[7]||p[8]||p[9]||p[10])return 0;
 for(i=0;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x17u;a->slot=0u;a->nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 a->index=(uint16_t)((bba_a_valid?1u:0u)|(bbau_bc_valid[0]?2u:0u)|(bbau_bc_valid[1]?4u:0u));
 a->status=BBA_R_LOCKED; /* presence means never permission */
 return 1;
}
static int stageaw_progress_request(const uint8_t *p,uint32_t n,bba_reply *a){
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x18u||p[7]||p[8]||p[9]||p[10])return 0;
 for(i=0u;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x18u;a->slot=stageaw_boot.slot;
 a->nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 a->index=(uint16_t)(stageaw_boot.valid_mask|((uint16_t)stageaw_boot.failed_mask<<3u));
 a->status=BBA_R_LOCKED; /* reporting validation NEVER grants flash write */
 return 1;
}

static __attribute__((used,noinline)) uint32_t bbx_receipt_service(void){
 const uint8_t *p;uint32_t n,i,sum=0u; bba_reply a;
 uint8_t wire[15];int idle,accepted;const int blank=0,backup_attested=0,explicit_replace_anyway=0;
 /* Runs from service_update() in the foreground, never in boot/interrupt.
  * No XIP sample reads until at least 5000ms after the boot splash.\n  * Then at most one 256-byte audio CRC page per quiet service tick. */
 idle=flash_ok&&!recovery_mode&&!bb430_seq_running&&!bb40_preview.active&&!fm1_in.notes&&bb40_audio_idle();
 if(idle && (uint32_t)(bb_ms()-stageax_boot_epoch_ms)>=5000u)stageaw_validation_tick();
 if(!ota_frame_get(&p,&n))return 0u;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0u;
 stageaw_set_permissions();
 if(stageaw_progress_request(p,n,&a)||stageaw_capability_request(p,n,&a)||stageaw_status_request(p,n,&a)){
  accepted=1;
 }else{
  /* Unified, slot-aware 0x10..0x15 receiver. All destructive commands are
   * denied by BOTH compile-time and runtime write authority. Blank/backup
   * attestation is NOT inferred from the presence of a connected Companion. */
  accepted=bbav_bbx1_receive(&stageaw_transfer,&stageaw_storage,p,n,
    bb_ms(),idle,blank,backup_attested,explicit_replace_anyway,&a);
 }
 if(!accepted)return 0u;
 ota_frame_done();
 wire[0]=0xF0u;wire[1]=0x7Du;wire[2]=0x42u;wire[3]=0x42u;wire[4]=0x02u;
 wire[5]=0x60u;wire[6]=a.op;wire[7]=(uint8_t)(a.nonce&0x7Fu);
 wire[8]=(uint8_t)(a.nonce>>7u);wire[9]=a.slot;
 wire[10]=(uint8_t)(a.index&0x7Fu);wire[11]=(uint8_t)(a.index>>7u);
 wire[12]=a.status;
 for(i=1u;i<13u;i++)sum+=wire[i];
 wire[13]=(uint8_t)((0x7Fu-(sum&0x7Fu))&0x7Fu);wire[14]=0xF7u;
 (void)ota_wire_send(wire,sizeof wire);
 return 1u;
}
