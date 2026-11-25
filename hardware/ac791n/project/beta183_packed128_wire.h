/* SPDX-License-Identifier: GPL-3.0-only
 * Offline combined B183 receiver/reply candidate; NOT linked into firmware.
 * 0x07/0x28 packed capability, 0x07/0x29 packed read; preserve 0x20/0x27.
 */
#ifndef B183_PACKED128_WIRE_H
#define B183_PACKED128_WIRE_H
#include "beta183_drum_bulk_read_core.h"
#include "beta183_packed128_codec.h"
#define B183_PACK_CAPS 0x28u
#define B183_PACK_READ 0x29u
static int b183_packed_receive(const b183_read_backend *backend,
                              uint8_t idle,uint8_t flash_ok,
                              const uint8_t *req,size_t n,b183_answer *a){
    uint8_t mapped[B183_REQ_DATA_SIZE];
    unsigned i,sum=0u;
    int accepted;
    if(!req||!a||n<5u||req[4]<B183_PACK_CAPS||
       req[4]>B183_PACK_READ)
        return b183_receive(backend,idle,flash_ok,req,n,a);
    if(req[0]!=0x7du||req[1]!=0x42u||req[2]!=0x42u||req[3]!=0x07u)
        return 0;
    /* Validate original bytes BEFORE changing checksum/opcode. */
    if(n!=sizeof(mapped))
        return b183_receive(backend,idle,flash_ok,req,n,a);
    for(i=0;i<n;i++){
        if(req[i]>127u)return b183_receive(backend,idle,flash_ok,req,n,a);
        mapped[i]=req[i];sum+=req[i];
    }
    if((sum&127u)!=127u)
        return b183_receive(backend,idle,flash_ok,req,n,a);
    mapped[4]=req[4]==B183_PACK_CAPS?B183_CAPS:B183_READ128;
    mapped[11]=(uint8_t)((127u-((sum-req[11]-req[4]+mapped[4])&127u))&127u);
    accepted=b183_receive(backend,idle,flash_ok,mapped,n,a);
    if(accepted)a->op=req[4];
    return accepted;
}
static size_t b183_packed_reply(b183_answer *a,uint8_t *out,size_t cap){
    size_t i;
    unsigned sum=0u;
    uint8_t with_data;
    if(!a||!out)return 0u;
    if(a->op!=B183_PACK_READ||!a->with_data)
        return b183_reply(a,out,cap);
    if(cap<B183_PACK_FRAME)return 0u;
    /* Reuse the legacy header, then replace its checksum/end with payload. */
    with_data=a->with_data;a->with_data=0u;
    i=b183_reply(a,out,cap);a->with_data=with_data;
    if(i!=B183_CAPS_REPLY)return 0u;
    if(b183_pack128(a->data,B183_BLOCK,out+13u,cap-13u)!=B183_PACK_DATA)
        return 0u;
    for(i=1u;i<B183_PACK_FRAME-2u;i++)sum+=out[i];
    out[B183_PACK_FRAME-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[B183_PACK_FRAME-1u]=0xf7u;
    return B183_PACK_FRAME;
}
#endif
