/* SPDX-License-Identifier: GPL-3.0-only
 * BK11J production OTA service for 0x04 DX7 bank messages.
 * No flash adapter, NOR base address, or caller-authorized writes exist.
 * Caps returns LOCKED and BEGIN returns LOCKED BEFORE erase/program.
 * Other existing 0x02, 0x03, OTA namespaces fall through untouched.
 */
#include "bk11i_bank_write.c"
#include "bk11j_wire.c"
static const char bk11j_marker[] __attribute__((used)) =
    "BK11J-USB04-DX7-WRITES-LOCKED-NO-NOR-ADDRESS";
static bk11j_receiver bk11j_runtime;
static __attribute__((noinline,used)) uint32_t bk11j_usb_service(void){
    const uint8_t *frame;uint32_t n;bk11j_reply ack;uint8_t out[BK11J_MAX_TX];size_t len;
    bk11j_permission permission={0};
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x04u)return 0u;
    /* IMPORTANT: no adapter is passed. Even forged Mac flags cannot write. */
    if(!bk11j_receive(&bk11j_runtime,0,&permission,frame,(size_t)n,&ack))return 0u;
    ota_frame_done();
    len=bk11j_encode_reply(&ack,out,sizeof(out));
    if(len)(void)ota_wire_send(out,(uint32_t)len);
    return 1u;
}
