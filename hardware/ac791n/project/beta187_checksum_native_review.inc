/* SPDX-License-Identifier: GPL-3.0-only
 * Native review only. Read fixed banks using existing bounded read/validators.
 */
#ifndef B187_LINK_REVIEW_ONLY
#error "B187 review only; no FWSC"
#endif
#include "beta187_checksum_core.h"
/* The B183 include locally maps its old idle call to this common gate.
 * B186 dispatcher remains first, so other frames cancel its read session.
 */
static uint8_t b187_idle(void){return b186_idle();}
static int b187_digest(void *ctx,uint8_t op,uint8_t item,uint32_t *crc){
    uint8_t chunk[32];unsigned i;uint32_t c=0u;
    (void)ctx;
    if(!crc)return -1;
    if(op==B187_BANK_CRC&&item<4u)return b186_validate(0,item,crc);
    if(op!=B187_DRUM_CRC||item>=B183_SECTORS)return -1;
    for(i=0u;i<B183_SECTOR_SIZE/32u;i++){
        if(b126_flash_read(0,B183_BASE+(uint32_t)item*B183_SECTOR_SIZE+i*32u,chunk,32u))
            return -1;
        c=bf_crc32(c,chunk,32u);
    }
    *crc=c;return 0;
}
static __attribute__((noinline,used,minsize)) uint32_t b187_checksum_usb_review(void){
    const uint8_t *frame;uint32_t n;size_t len;
    uint8_t out[B187_REPLY];b183_answer answer;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<5u||frame[0]!=0x7du||frame[1]!=0x42u||frame[2]!=0x42u||
       frame[3]!=0x07u||(frame[4]!=B187_BANK_CRC&&frame[4]!=B187_DRUM_CRC))return 0u;
    if(b183_review_tx_failed){ota_frame_done();return 1u;}
    (void)b187_receive(b187_digest,0,b187_idle(),frame,n,&answer);
    ota_frame_done();
    len=b187_reply(&answer,out,sizeof(out));
    if(!len||ota_wire_send(out,(uint32_t)len)!=0)b183_review_tx_failed=1u;
    return 1u;
}
