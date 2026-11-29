/* SPDX-License-Identifier: GPL-3.0-only
 * Additive READ ONLY native link review. Existing 0x03/04/05/06 unchanged.
 */
#ifndef B186_LINK_REVIEW_ONLY
#error "B186 native review only; do not package"
#endif
#include "beta195_packed_restore_core.h"
static b195_session b195_live;
#if BF_SLOTS != 3u || BF_AUDIO_BYTES != 76800u || BF_HDR_BYTES != 1024u || BF_BASE != 0xA0000u || BF_END != 0xD9000u || BK11K_BASE != 0xD9000u || BK11K_END != 0xDB000u || BK11I_BYTES != 8192u
#error "B186 existing bank geometry differs"
#endif
static b186_session b186_live;
static uint8_t b186_tx_failed;
static int b186_validate(void *ctx,uint8_t bank,uint32_t *crc){
    (void)ctx;
    if(!crc)return -1;
    if(bank<3u){
        bf_store readonly={0};readonly.read=stagebi_hal_read;
        return bf_slot_valid(&readonly,bank,crc)==1?0:-1;
    }
    if(bank==3u&&bk11k_region_state()==1){
        *crc=bf_crc32(0u,(const uint8_t*)(uintptr_t)FM1_XIP(BK11K_BASE),BK11I_BYTES);
        return 0;
    }
    return -1;
}
static int b186_read(void *ctx,uint8_t bank,uint32_t offset,uint8_t *dst,uint32_t n){
    uint32_t base;unsigned i;
    (void)ctx;
    if(!dst||n!=128u||(offset&127u)||bank>=4u)return -1;
    if(bank<3u){
        if(offset>BF_AUDIO_BYTES-128u)return -1;
        base=bf_address(bank)+BF_HDR_BYTES+offset;
        for(i=0u;i<4u;i++)if(stagebi_hal_read(0,base+i*32u,dst+i*32u,32u))return -1;
    }else{
        if(offset>BK11I_BYTES-128u)return -1;
        base=BK11K_BASE+offset;
        for(i=0u;i<4u;i++)if(bk11k_raw(0,base+i*32u,dst+i*32u,32u))return -1;
    }
    return 0;
}
static uint8_t b186_idle(void){
    return b170_idle()&&!stagebi_usb_receiver.mode&&!bk11j_runtime.phase&&
           !bk11j_runtime.read_active&&!b126_live.mode&&
           (b170_restore_lease.phase==B170_NONE||
            b170_restore_lease.phase==B170_DONE||b170_restore_lease.phase==B170_REVOKED);
}
static __attribute__((noinline,used,minsize)) uint32_t b186_bank_usb_review(void){
    const uint8_t *frame;uint32_t n;size_t len;
    uint8_t out[B183_PACK_FRAME];b183_answer answer;
    b186_backend backend={b186_validate,b186_read,bf_crc32,0};
    if(!ota_frame_get(&frame,&n))return 0u;
    /* Any observed intervening non-B186 frame ends only this read session.
     * Legacy services, write backup flags and lease are untouched. */
    if(n<5u||frame[0]!=0x7du||frame[1]!=0x42u||frame[2]!=0x42u||
       frame[3]!=0x07u||frame[4]<B186_CAPS||frame[4]>B186_END){
        b186_live.active=0u;return 0u;
    }
    if(b186_tx_failed||b183_review_tx_failed){ota_frame_done();return 1u;}
    (void)b186_receive(&b186_live,&backend,b186_idle(),bb_ms(),frame,n,&answer);
    ota_frame_done();
    len=b186_reply(&answer,out,sizeof(out));
    if(!len||ota_wire_send(out,(uint32_t)len)!=0){
        b186_live.active=0u;b186_tx_failed=1u;b183_review_tx_failed=1u;b195_live.proof.valid=0u;
    }else if(answer.op==B186_END&&answer.status==B186_VERIFIED){
        b195_note_backup(&b195_live,answer.sector,answer.nonce,b186_live.expected,bb_ms());
    }else if(answer.status!=B183_OK&&answer.status!=B183_ACCEPT){
        b195_live.proof.valid=0u;
    }
    return 1u;
}
