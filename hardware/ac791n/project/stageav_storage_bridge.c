/* Stage AV / FM-1_799: ONE A/B/C BBX1 receiver, ONE A/B/C transaction engine.
 * Review-only source. Destructive operations are compiled out, not merely
 * hidden behind an untrusted host-provided flag. No manufacturer-VM writes. */
#include "bbav_bbx1_abc.h"
#define STAGEAV_WRITE_GATE 0u
#if STAGEAV_WRITE_GATE != 0
#error "Stage AV NOR writer must remain physically disabled"
#endif
#if BBA_SLOT_END != 0x93000u || BBA_AUDIO != 76800u || BBA_HEADER != 1024u
#error "Stage AV unexpected one-copy phrase layout"
#endif
static bbau_io stageav_storage;
static bbav_bbx1 stageav_transfer;
static const char stageav_marker[] __attribute__((used)) =
 "BBX1-ABC-UNIFIED-AV-799-WRITE-LOCKED";

/* The only actual flash IO permitted by the review bridge is bounded XIP.
 * Future NOR erase/program requires a separate, explicitly authorised and
 * independently tested adapter; packet contents never grant permission. */
static int stageav_locked_erase(void *ctx,uint32_t off){(void)ctx;(void)off;return -1;}
static int stageav_locked_program(void *ctx,uint32_t off,const uint8_t *p,uint32_t n){
 (void)ctx;(void)off;(void)p;(void)n;return -1;
}
static void stageav_invalidate_playback(void *ctx,uint8_t slot){
 (void)ctx;
 if(slot==0u)bba_a_valid=0u;
 else if(slot<=2u)bbau_bc_valid[slot-1u]=0u;
}
static void stageav_validate_playback(void *ctx,uint8_t slot){
 (void)ctx;
 /* Called only AFTER readback/commit CRC succeeds in the shared engine. */
 if(slot==0u)bba_a_valid=1u;
 else if(slot<=2u)bbau_bc_valid[slot-1u]=1u;
}
static void stageav_set_permissions(void){
 stageav_storage.ctx=0;
 stageav_storage.read=stageav_xip_read;
 stageav_storage.erase4k=stageav_locked_erase;
 stageav_storage.program=stageav_locked_program;
 stageav_storage.invalidate_playback=stageav_invalidate_playback;
 stageav_storage.validate_playback=stageav_validate_playback;
 stageav_storage.owned_by_bboy=1u; /* candidate packaged slot; NOT device grant */
 stageav_storage.write_authorised=0u; /* hard-locked regardless of USB packet */
}
static int stageav_status_request(const uint8_t *p,uint32_t n,bba_reply *a){
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x16u||p[7]||p[8]||p[9]||p[10])return 0;
 for(i=0;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x16u;a->slot=0u;a->nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 a->index=bba_a_valid?1u:0u;
 a->status=bba_a_valid?BBA_R_VERIFIED:BBA_R_CRC;
 return 1;
}
static int stageav_capability_request(const uint8_t *p,uint32_t n,bba_reply *a){
 uint32_t i,sum=0u;
 if(!p||!a||n!=12u||p[4]!=0x17u||p[7]||p[8]||p[9]||p[10])return 0;
 for(i=0;i<n;i++){if(p[i]>127u)return 0;sum+=p[i];}
 if((sum&127u)!=127u)return 0;
 a->op=0x17u;a->slot=0u;a->nonce=(uint16_t)(p[5]|(uint16_t)p[6]<<7u);
 a->index=(uint16_t)((bba_a_valid?1u:0u)|(bbau_bc_valid[0]?2u:0u)|(bbau_bc_valid[1]?4u:0u));
 a->status=BBA_R_LOCKED; /* presence means never permission */
 return 1;
}
static __attribute__((used,noinline)) uint32_t bbx_receipt_service(void){
 const uint8_t *p;uint32_t n,i,sum=0u; bba_reply a;
 uint8_t wire[15];int idle,accepted;const int blank=0,backup_attested=0,explicit_replace_anyway=0;
 if(!ota_frame_get(&p,&n))return 0u;
 if(n<4u||p[0]!=0x7Du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x02u)return 0u;
 stageav_set_permissions();
 idle=!bb430_seq_running&&!bb40_preview.active&&!fm1_in.notes&&bb40_audio_idle();
 if(stageav_capability_request(p,n,&a)||stageav_status_request(p,n,&a)){
  accepted=1;
 }else{
  /* Unified, slot-aware 0x10..0x15 receiver. All destructive commands are
   * denied by BOTH compile-time and runtime write authority. Blank/backup
   * attestation is NOT inferred from the presence of a connected Companion. */
  accepted=bbav_bbx1_receive(&stageav_transfer,&stageav_storage,p,n,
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
