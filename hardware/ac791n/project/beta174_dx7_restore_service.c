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
static __attribute__((noinline,used,minsize)) uint32_t bk11j_usb_service(void){
 const uint8_t *frame;uint32_t n;bk11j_reply ack;uint8_t out[BK11J_MAX_TX];size_t len;
 bk11j_permission permission={0};bk11i_flash f;int state;
 uint8_t op=0u,lease_begin=0u;uint16_t wire_nonce=0u;
 uint32_t begin_crc=0u,now=0u;
 if(!ota_frame_get(&frame,&n))return 0u;
 if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
    frame[2]!=0x42u||frame[3]!=0x04u)return 0u;
 f=bk11k_flash();
 wire_nonce=n>=7u?(uint16_t)((frame[5]&127u)|
                ((uint16_t)(frame[6]&127u)<<7u)):0u;
 permission.idle=b170_idle();
 /* Read-only CAPS/READ operations are available with validated bank,
  * even without the physical confirmation chord. BEGIN is destructive. */
 if(n>=12u&&frame[4]==BK11J_BEGIN&&permission.idle){
   state=bk11k_region_state();
   permission.device_confirmed=b170_home()&&b170_physical_chord()&&state>=0;
   now=bb_ms();op=frame[4];
   if(n==20u&&state>=0){
     begin_crc=b171_begin_crc(frame);
     permission.device_confirmed=b171_begin_permission(B170_S04,0u,op,
        begin_crc,now,permission.idle,b170_home(),permission.device_confirmed,
        &lease_begin);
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
 }else{
   /* In the original adapter op was decoded here for non-BEGIN frames. */
   op=n>=5u?frame[4]:0u;
   uint8_t event=op==BK11J_VERIFY?B172_EVENT_COMMIT:
                 op==BK11J_ABORT?B172_EVENT_ABORT:
                 op==BK11J_READ_END?B172_EVENT_READ_END:B172_EVENT_OTHER;
   uint8_t flags=(uint8_t)((ack.status==BK11J_ACCEPT?B172_REPLY_ACCEPT:0u)|
                           (ack.status==BK11J_VERIFIED?B172_REPLY_VERIFIED:0u));
   b172_note_reply(B170_S04,event,flags,0u,wire_nonce,
                   bb_ms(),permission.idle,b170_home());
 }
 ota_frame_done();
 len=bk11j_encode_reply(&ack,out,sizeof(out));
 if(len)(void)ota_wire_send(out,(uint32_t)len);
 return 1u;
}
