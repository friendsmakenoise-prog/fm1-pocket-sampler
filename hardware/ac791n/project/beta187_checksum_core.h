/* SPDX-License-Identifier: GPL-3.0-only
 * Read-only advisory CRC32 queries, fixed banks/sectors, no write proof.
 */
#ifndef B187_CHECKSUM_CORE_H
#define B187_CHECKSUM_CORE_H
#include "beta183_drum_bulk_read_core.h"
#define B187_BANK_CRC 0x2eu
#define B187_DRUM_CRC 0x2fu
#define B187_REPLY 23u
typedef int (*b187_digest_fn)(void*,uint8_t,uint8_t,uint32_t*);
static int b187_receive(b187_digest_fn digest,void *ctx,uint8_t idle,
                        const uint8_t *p,size_t n,b183_answer *a){
    unsigned i,sum=0u;uint32_t crc=0u;
    if(!p||!a||n<5u||p[0]!=0x7du||p[1]!=0x42u||
       p[2]!=0x42u||p[3]!=0x07u||
       (p[4]!=B187_BANK_CRC&&p[4]!=B187_DRUM_CRC))return 0;
    a->op=p[4];a->nonce=0u;a->index=0u;a->sector=0u;
    a->status=B183_INVALID;a->with_data=0u;
    if(n!=12u)return 1;
    for(i=0u;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
    a->nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));a->sector=p[7];
    if((sum&127u)!=127u||!a->nonce||p[8]||p[9]||p[10]||
       a->sector>=(a->op==B187_BANK_CRC?4u:B183_SECTORS))return 1;
    if(!idle||!digest){a->status=B183_LOCKED;return 1;}
    if(digest(ctx,a->op,a->sector,&crc)){a->status=B183_IO;return 1;}
    for(i=0u;i<4u;i++)a->data[i]=(uint8_t)(crc>>(8u*i));
    a->status=B183_ACCEPT;a->with_data=1u;return 1;
}
static size_t b187_reply(b183_answer *a,uint8_t *out,size_t cap){
    unsigned i,sum=0u;size_t n;
    if(!a||!out)return 0u;
    if(!a->with_data)return b183_reply(a,out,cap);
    if(cap<B187_REPLY)return 0u;
    a->with_data=0u;n=b183_reply(a,out,cap);a->with_data=1u;
    if(n!=B183_CAPS_REPLY)return 0u;
    for(i=0u;i<4u;i++){
        out[13u+i*2u]=(uint8_t)(a->data[i]>>4u);
        out[14u+i*2u]=(uint8_t)(a->data[i]&15u);
    }
    for(i=1u;i<B187_REPLY-2u;i++)sum+=out[i];
    out[B187_REPLY-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[B187_REPLY-1u]=0xf7u;return B187_REPLY;
}
#endif
