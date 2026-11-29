/* SPDX-License-Identifier: GPL-3.0-only
 * Compile/link experiment ONLY. No FWSC, device or installation approval.
 * Separate from the deliberately blocked 271B native adapter.
 */
#ifndef B183_PACKED_LINK_REVIEW_ONLY
#error "B183 packed adapter restricted to the non-installable link review"
#endif
#include "beta183_packed128_wire.h"
#if B183_BASE != B126_BASE || B183_END != B126_END || B183_BLOCK != 4u*B126_CHUNK
#error "B183 original BBD1 read geometry changed"
#endif
static int b183_review_read(void *unused,uint32_t addr,uint8_t *dst,uint32_t n){
    unsigned i;
    (void)unused;
    if(!flash_ok||!dst||n!=B183_BLOCK||addr<B183_BASE||
       addr>B183_END-B183_BLOCK||(addr&(B183_BLOCK-1u)))return -1;
    for(i=0;i<4u;i++)
        if(b126_flash_read(0,addr+i*B126_CHUNK,dst+i*B126_CHUNK,B126_CHUNK))
            return -1;
    return 0;
}
/* After a possible partial send, refuse subsequent packed traffic until
 * reboot. This is a conservative diagnostic latch, not parser recovery. */
static uint8_t b183_review_tx_failed;
static __attribute__((noinline,used,minsize)) uint32_t b183_packed_usb_review(void){
    const uint8_t *frame;
    uint32_t n;
    uint8_t out[B183_PACK_FRAME];
    b183_answer answer;
    b183_read_backend backend={b183_review_read,0};
    size_t len;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<5u||frame[0]!=0x7du||frame[1]!=0x42u||frame[2]!=0x42u||
       frame[3]!=0x07u||(frame[4]!=B183_PACK_CAPS&&frame[4]!=B183_PACK_READ))
        return 0u;
    if(b183_review_tx_failed){ota_frame_done();return 1u;}
    (void)b183_packed_receive(&backend,b170_idle(),flash_ok,frame,n,&answer);
    ota_frame_done();
    len=b183_packed_reply(&answer,out,sizeof(out));
    if(!len||ota_wire_send(out,(uint32_t)len)!=0)b183_review_tx_failed=1u;
    return 1u;
}
