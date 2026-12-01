/* SPDX-License-Identifier: GPL-3.0-only
 * B197 packed drum write adapter. Reuses the original B126 state machine.
 * 0x07/35 CAPS,36 BEGIN,37 SELECT,38 DATA128,39 SEAL,3a VERIFY,3b ABORT.
 * All controls retain B126 payloads (BEGIN adds expected new plaintext CRC).
 * No raw addresses, no new flash HAL. Single-copy app-tail NOT power atomic.
 */
#ifndef B197_DRUM_PACKED_CORE_H
#define B197_DRUM_PACKED_CORE_H
#include "beta126_drum_wire_core.h"
#include "beta195_packed_restore_core.h"
#define B197_CAPS 0x35u
#define B197_BEGIN 0x36u
#define B197_SELECT 0x37u
#define B197_DATA 0x38u
#define B197_SEAL 0x39u
#define B197_VERIFY 0x3au
#define B197_ABORT 0x3bu
#define B197_TIMEOUT 10000u
typedef struct {uint32_t last_ms,new_crc;uint16_t nonce;uint8_t active;} b197_session;
static inline void b197_stop(b197_session*s,b126_receiver*r){
    if(s->active)b126_halt(r);
    s->active=0u;
}
static inline void b197_tick(b197_session*s,b126_receiver*r,uint8_t idle,uint32_t now){
    if(s->active&&(!idle||(uint32_t)(now-s->last_ms)>=B197_TIMEOUT))b197_stop(s,r);
}
static inline uint8_t b197_legacy(b126_receiver*r,const b126_backend*f,uint8_t idle,
        uint8_t physical,uint8_t op,uint16_t nonce,uint8_t sector,uint16_t index,
        const uint8_t*raw,uint8_t count){
    uint8_t p[B126_FRAME_MAX]={0x7d,0x42,0x42,5,op,(uint8_t)(nonce&127u),
        (uint8_t)(nonce>>7u),sector,(uint8_t)(index&127u),(uint8_t)(index>>7u),count};
    unsigned i,sum=0u;size_t n=12u+2u*count;b126_answer answer;
    for(i=0u;i<count;i++){p[11u+2u*i]=raw[i]>>4u;p[12u+2u*i]=raw[i]&15u;}
    for(i=0u;i<n-1u;i++)sum+=p[i];
    p[n-1u]=(uint8_t)(127u-(sum&127u));
    (void)b126_receive(r,f,idle,physical,p,n,&answer);
    return answer.status;
}
/* verify_new must check expected plaintext CRC before existing final mount. */
typedef int (*b197_verify_new_fn)(void*,uint32_t);
static inline int b197_receive(b197_session*s,b126_receiver*r,const b126_backend*f,
        b197_verify_new_fn verify_new,uint8_t idle,uint8_t physical,uint32_t now,
        const uint8_t*p,size_t n,b183_answer*a){
    uint8_t op,sector,count,raw[128],status=B126_INVALID;uint16_t nonce,index;
    unsigned i,sum=0u;
    if(!s||!r||!p||!a||n<5u||p[0]!=0x7du||p[1]!=0x42u||p[2]!=0x42u||
       p[3]!=7u||p[4]<B197_CAPS||p[4]>B197_ABORT)return 0;
    *a=(b183_answer){0};a->op=p[4];a->status=B126_INVALID;
    b197_tick(s,r,idle,now);
    if(n<12u||n>B195_DATA_BODY)goto fail;
    for(i=0u;i<n;i++){if(p[i]>127u)goto fail;sum+=p[i];}
    op=p[4];nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));sector=p[7];
    index=(uint16_t)(p[8]|((uint16_t)p[9]<<7u));count=p[10];
    a->nonce=nonce;a->sector=sector;a->index=index;
    if((sum&127u)!=127u||!nonce||
       (op==B197_BEGIN?(sector<1u||sector>16u):op==B197_SELECT||op==B197_DATA||op==B197_SEAL?
       sector>=B126_COUNT:sector!=0u)||
       (op==B197_DATA?index>=32u:index!=0u))goto fail;
    if(op==B197_DATA){
        if(n!=B195_DATA_BODY||count||!b195_unpack(p+11u,raw))goto fail;
    }else{
        if(count!=((op==B197_BEGIN||op==B197_SELECT)?8u:0u)||n!=12u+2u*count)goto fail;
        for(i=0u;i<count;i++){
            if(p[11u+2u*i]>15u||p[12u+2u*i]>15u)goto fail;
            raw[i]=(uint8_t)((p[11u+2u*i]<<4u)|p[12u+2u*i]);
        }
    }
    if(!idle||!f||!verify_new){status=B126_LOCKED;goto fail;}
    if(op==B197_CAPS){if(s->active||r->mode){status=B126_BUSY;goto fail;}a->status=B126_OK;return 1;}
    if(op==B197_BEGIN){
        if(s->active||r->mode){status=B126_BUSY;goto fail;}
        if(!physical||b195_u32(raw)==b195_u32(raw+4u)){status=B126_LOCKED;goto fail;}
        status=b197_legacy(r,f,idle,physical,B126_BEGIN,nonce,sector,0u,raw,4u);
        if(status!=B126_ACCEPT)goto fail;
        s->active=1u;s->nonce=nonce;s->new_crc=b195_u32(raw+4u);s->last_ms=now;
        a->status=status;return 1;
    }
    if(!s->active||s->nonce!=nonce){status=B126_SESSION;goto fail;}
    if(op==B197_ABORT){b197_stop(s,r);a->status=B126_ACCEPT;return 1;}
    if(op==B197_SELECT){
        /* Unlike legacy path, packed transport does NOT replay erase ACKs. */
        if(r->mode!=1u){status=B126_ORDER;goto fail;}
        status=b197_legacy(r,f,idle,0u,B126_SELECT,nonce,sector,0u,raw,8u);
    }else if(op==B197_DATA){
        if(r->mode!=2u||r->sector!=sector||r->next!=index*4u){status=B126_ORDER;goto fail;}
        for(i=0u;i<4u;i++){
            status=b197_legacy(r,f,idle,0u,B126_DATA,nonce,sector,(uint16_t)(index*4u+i),raw+i*32u,32u);
            if(status!=B126_ACCEPT)goto fail;
        }
    }else if(op==B197_SEAL){
        if(r->mode!=2u){status=B126_ORDER;goto fail;}
        status=b197_legacy(r,f,idle,0u,B126_SEAL,nonce,sector,0u,0,0u);
    }else{
        if(r->mode!=1u||!r->meta0||!r->meta1||!r->has_audio){status=B126_ORDER;goto fail;}
        if(verify_new(f->ctx,s->new_crc)){status=B126_CRC;goto fail;}
        status=b197_legacy(r,f,idle,0u,B126_VERIFY,nonce,0u,0u,0,0u);
        if(status!=B126_VERIFIED)goto fail;
        s->active=0u;a->status=status;return 1;
    }
    if(status!=(op==B197_SEAL?B126_VERIFIED:B126_ACCEPT))goto fail;
    s->last_ms=now;a->status=status;return 1;
fail:
    b197_stop(s,r);a->status=status;return 1;
}
#endif
