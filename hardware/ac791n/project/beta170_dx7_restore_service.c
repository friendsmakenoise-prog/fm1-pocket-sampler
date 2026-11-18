/* SPDX-License-Identifier: GPL-3.0-only
 * BK11K: experimental B-Boy ONLY DX7 physical NOR, no firmware packager.
 * Namespaces 0x02/0x03 and OTA remain unchanged. Device confirmations
 * are physical and never accepted from forged Mac protocol flags.
 */
#define BK11K_PHYSICAL_BACKEND 1
#include "bk11k_bank_write.c"
#include "bk11k_wire.c"
#include "bk11k_nor_hal.c"
static const char bk11k_marker[] __attribute__((used)) =
    "BK11K-DX7-D9000-DB000-PHYSICAL-BBOY-ONLY-REVIEW";
static bk11j_receiver bk11j_runtime;
static __attribute__((noinline,used)) uint32_t bk11j_usb_service(void){
 const uint8_t *frame;uint32_t n;bk11j_reply ack;uint8_t out[BK11J_MAX_TX];size_t len;
 bk11j_permission permission={0};bk11i_flash f;int state;
 uint8_t op=0u,lease_begin=0u;uint16_t wire_nonce=0u;
 uint32_t begin_crc=0u,now=0u;
 if(!ota_frame_get(&frame,&n))return 0u;
 if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
    frame[2]!=0x42u||frame[3]!=0x04u)return 0u;
 f=bk11k_flash();
 permission.idle=flash_ok&&!bb430_seq_running&&!bb40_preview.active&&
       !fm1_in.notes&&bb40_audio_idle()&&bb71_snapshot_allowed(fm1_in.notes);
 /* Read-only CAPS/READ operations are available with validated bank,
  * even without the physical confirmation chord. BEGIN is destructive. */
 if(n>=12u&&frame[4]==BK11J_BEGIN&&permission.idle){
   uint32_t chord=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL);
   state=bk11k_region_state();
   permission.device_confirmed=(bb430_page==BB430_PAGE_HOME)&&
       ((fm1_in.buttons&chord)==chord) && state>=0;
   now=bb_ms();op=frame[4];
   if(n==20u&&state>=0){
     wire_nonce=(uint16_t)(frame[5]&127u)|
           ((uint16_t)(frame[6]&127u)<<7u);
     begin_crc=(uint32_t)((frame[11]<<4u)|frame[12]) |
           ((uint32_t)((frame[13]<<4u)|frame[14])<<8u) |
           ((uint32_t)((frame[15]<<4u)|frame[16])<<16u) |
           ((uint32_t)((frame[17]<<4u)|frame[18])<<24u);
     if(b170_restore_lease.phase==B170_ARMED){
       lease_begin=(uint8_t)b170_probe(&b170_restore_lease,
           B170_S04,0u,op,begin_crc,now,permission.idle,b170_home());
       permission.device_confirmed=lease_begin;
       if(!lease_begin)b170_revoke(&b170_restore_lease);
     }else if(b170_restore_lease.phase>=B170_PREPARE&&
              b170_restore_lease.phase<=B170_VERIFIED)
       permission.device_confirmed=0;
   }
   /* Current 0x04 BEGIN wire packet is an explicit Mac replace request;
    * a previously occupied BK11 bank must have been streamed/read-verified
    * in THIS boot before replacement. Mac must also save those bytes. */
   permission.mac_explicit_replace=1;
   permission.mac_backup_verified=(state==0 || (state==1 && bk11j_runtime.backup_proven));
 }
 (void)bk11j_receive(&bk11j_runtime,&f,&permission,frame,(size_t)n,&ack);
 /* Backup proof, original BK11 validation, idle gate and NOR bounds
  * are NOT overridden by this restore lease. */
 if(lease_begin&&ack.status==BK11J_ACCEPT){
   (void)b170_accepted(&b170_restore_lease,
        B170_S04,0u,op,begin_crc,wire_nonce,now);
 }else if(b170_restore_lease.phase==B170_ACTIVE&&
          b170_restore_lease.plan[b170_restore_lease.index].service==B170_S04){
   now=bb_ms();op=n>=5u?frame[4]:0u;
   if(op==BK11J_VERIFY)
     b170_observe_commit(&b170_restore_lease,B170_S04,
         b170_restore_lease.write_nonce,now,
         ack.status==BK11J_VERIFIED);
   else if(op==BK11J_ABORT)b170_revoke(&b170_restore_lease);
   else if(ack.status==BK11J_ACCEPT)
     b170_activity(&b170_restore_lease,B170_S04,
         b170_restore_lease.write_nonce,now,permission.idle,b170_home());
   else b170_revoke(&b170_restore_lease);
 }else if(b170_restore_lease.phase==B170_COMMITTED&&
          b170_restore_lease.plan[b170_restore_lease.index].service==B170_S04){
    now=bb_ms();op=n>=5u?frame[4]:0u;
    if(op==BK11J_READ_END)
      b170_observe_readback(&b170_restore_lease,B170_S04,now,
          ack.status==BK11J_VERIFIED);
    else if(ack.status==BK11J_ACCEPT)
      b170_activity(&b170_restore_lease,B170_S04,
          b170_restore_lease.write_nonce,now,permission.idle,b170_home());
    else b170_revoke(&b170_restore_lease);
 }
 ota_frame_done();
 len=bk11j_encode_reply(&ack,out,sizeof(out));
 if(len)(void)ota_wire_send(out,(uint32_t)len);
 return 1u;
}
