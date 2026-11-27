/* SPDX-License-Identifier: GPL-3.0-only
 * B186 READ ONLY bank streaming review. No physical writer or grant of
 * legacy backup_proven. Four fixed logical banks, never arbitrary addresses.
 */
#ifndef B186_PACKED_BANK_CORE_H
#define B186_PACKED_BANK_CORE_H
#include "beta183_packed128_codec.h"
#include "beta183_drum_bulk_read_core.h"
#define B186_CAPS 0x2au
#define B186_OPEN 0x2bu
#define B186_READ 0x2cu
#define B186_END 0x2du
#define B186_VERIFIED 9u
#define B186_SESSION 8u
#define B186_CRC 5u
#define B186_BANKS 4u
#define B186_TIMEOUT_MS 10000u
typedef struct {
    int (*validate)(void *,uint8_t,uint32_t *);
    int (*read)(void *,uint8_t,uint32_t,uint8_t *,uint32_t);
    uint32_t (*crc)(uint32_t,const uint8_t *,size_t);
    void *ctx;
} b186_backend;
typedef struct {
    uint32_t expected,rolling,last_ms;
    uint16_t nonce,next;
    uint8_t bank,active;
} b186_session;
static uint16_t b186_blocks(uint8_t bank){
    return bank<3u?600u:bank==3u?64u:0u;
}
static int b186_receive(b186_session *s,const b186_backend *f,
                        uint8_t idle,uint32_t now,
                        const uint8_t *p,size_t n,b183_answer *a){
    unsigned i,sum=0u;
    uint8_t op,bank;
    uint16_t nonce,index;
    if(!s||!p||!a||n<5u||p[0]!=0x7du||p[1]!=0x42u||
       p[2]!=0x42u||p[3]!=0x07u||p[4]<B186_CAPS||p[4]>B186_END)return 0;
    a->op=p[4];a->nonce=0u;a->index=0u;a->sector=0u;
    a->status=B183_INVALID;a->with_data=0u;
    if(s->active&&(uint32_t)(now-s->last_ms)>=B186_TIMEOUT_MS)s->active=0u;
    if(n!=12u){s->active=0u;return 1;}
    for(i=0u;i<n;i++){if(p[i]>127u){s->active=0u;return 1;}sum+=p[i];}
    op=p[4];bank=p[7];nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));
    index=(uint16_t)(p[8]|((uint16_t)p[9]<<7u));
    a->nonce=nonce;a->index=index;a->sector=bank;
    if((sum&127u)!=127u||p[10]||!nonce||
       (op==B186_CAPS?(bank||index):
        (!b186_blocks(bank)||(op==B186_READ?index>=b186_blocks(bank):index!=0u)))){
        s->active=0u;return 1;
    }
    if(!idle||!f||!f->validate||!f->read||!f->crc){
        s->active=0u;a->status=B183_LOCKED;return 1;
    }
    if(op==B186_CAPS){
        s->active=0u;a->status=B183_OK;return 1;
    }
    if(op==B186_OPEN){
        /* New read-only session can replace an abandoned read, never a writer. */
        s->active=0u;
        if(f->validate(f->ctx,bank,&s->expected)!=0){a->status=B183_IO;return 1;}
        s->bank=bank;s->nonce=nonce;s->next=0u;s->rolling=0u;s->last_ms=now;
        s->active=1u;a->status=B183_ACCEPT;return 1;
    }
    if(!s->active||s->bank!=bank||s->nonce!=nonce){
        s->active=0u;a->status=B186_SESSION;return 1;
    }
    if(op==B186_END){
        s->active=0u;
        a->status=(s->next==b186_blocks(bank)&&s->rolling==s->expected)?
                   B186_VERIFIED:B186_CRC;
        return 1;
    }
    if(index!=s->next){s->active=0u;a->status=B186_SESSION;return 1;}
    if(f->read(f->ctx,bank,(uint32_t)index*128u,a->data,128u)!=0){
        s->active=0u;a->status=B183_IO;return 1;
    }
    s->rolling=f->crc(s->rolling,a->data,128u);s->next++;s->last_ms=now;
    a->status=B183_ACCEPT;a->with_data=1u;
    return 1;
}
static size_t b186_reply(b183_answer *a,uint8_t *out,size_t cap){
    size_t i;unsigned sum=0u;
    if(!a||!out)return 0u;
    if(!a->with_data)return b183_reply(a,out,cap);
    if(a->op!=B186_READ||cap<B183_PACK_FRAME)return 0u;
    a->with_data=0u;i=b183_reply(a,out,cap);a->with_data=1u;
    if(i!=B183_CAPS_REPLY||
       b183_pack128(a->data,128u,out+13u,cap-13u)!=B183_PACK_DATA)return 0u;
    for(i=1u;i<B183_PACK_FRAME-2u;i++)sum+=out[i];
    out[B183_PACK_FRAME-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[B183_PACK_FRAME-1u]=0xf7u;
    return B183_PACK_FRAME;
}
#endif
