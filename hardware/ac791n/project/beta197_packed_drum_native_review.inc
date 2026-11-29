/* SPDX-License-Identifier: GPL-3.0-only
 * B197 review adapter. Include after B195 adapter, before USB dispatcher.
 */
#ifndef B197_LINK_REVIEW_ONLY
#error "B197 review only"
#endif
#include "beta197_packed_drum_core.h"
static b197_session b197_live;
static const char b197_marker[] __attribute__((used))="B197 PACKED DRUM REVIEW";
static int b197_verify_new(void*ctx,uint32_t expected){
    const uint8_t*image=(const uint8_t*)(uintptr_t)FM1_XIP(B126_BASE);
    (void)ctx;
    return flash_ok&&b124_crc(image,B124_BYTES)==expected?0:-1;
}
static __attribute__((noinline,used,minsize)) uint32_t b197_usb_service(void){
    const uint8_t*frame;uint32_t n,now=bb_ms();uint8_t out[15],was=b197_live.active,idle;
    b183_answer answer;b126_backend f;
    /* B195 owns its own transaction. Let it refuse interleaving first. */
    if(b195_live.active)return 0u;
    idle=(uint8_t)(b170_idle()&&b170_home()&&!recovery_mode&&
        !stagebi_usb_receiver.mode&&!bk11j_runtime.phase&&!bk11j_runtime.read_active&&
        (was||!b126_live.mode)&&
        (b170_restore_lease.phase==B170_NONE||b170_restore_lease.phase==B170_DONE||
         b170_restore_lease.phase==B170_REVOKED));
    b197_tick(&b197_live,&b126_live,idle,now);
    if(was&&(usb.ota_req||usb.uboot_req)){
        b197_stop(&b197_live,&b126_live);usb.ota_req=0u;usb.uboot_req=0u;
        if(ota_frame_get(&frame,&n))ota_frame_done();
        return 1u;
    }
    if(!ota_frame_get(&frame,&n))return was?1u:0u;
    if(n<5u||frame[0]!=0x7du||frame[1]!=0x42u||frame[2]!=0x42u||frame[3]!=7u||
       frame[4]<B197_CAPS||frame[4]>B197_ABORT){
        if(was){b197_stop(&b197_live,&b126_live);ota_frame_done();return 1u;}
        return 0u;
    }
    b195_live.proof.valid=0u;
    if(b186_live.active){b186_live.active=0u;idle=0u;}
    if(usb.ota_req||usb.uboot_req||b183_review_tx_failed||b186_tx_failed){
        b197_stop(&b197_live,&b126_live);usb.ota_req=0u;usb.uboot_req=0u;
        ota_frame_done();return 1u;
    }
    f=b126_flash();
    (void)b197_receive(&b197_live,&b126_live,&f,b197_verify_new,idle,
        b170_physical_chord(),now,frame,n,&answer);
    ota_frame_done();
    if((was||b197_live.active)&&(usb.ota_req||usb.uboot_req)){
        b197_stop(&b197_live,&b126_live);usb.ota_req=0u;usb.uboot_req=0u;answer.status=B126_LOCKED;
    }
    if(b183_reply(&answer,out,sizeof(out))!=sizeof(out)||ota_wire_send(out,sizeof(out))!=0){
        b197_stop(&b197_live,&b126_live);b183_review_tx_failed=1u;
    }
    return 1u;
}
