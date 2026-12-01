/* SPDX-License-Identifier: GPL-3.0-only
 * B195 packed restore transaction core. No direct HAL, no arbitrary address.
 * 0x07 30 CAPS, 31 BEGIN, 32 DATA128, 33 FINISH, 34 ABORT.
 * BEGIN: 4-byte new CRC for proven erased bank; 10 bytes for occupied
 * (new CRC, old CRC, packed-read nonce LE16). Host must save the backup
 * before BEGIN; device proof is evidence of streamed bytes, not disk I/O.
 */
#ifndef B195_PACKED_RESTORE_CORE_H
#define B195_PACKED_RESTORE_CORE_H
#include "beta186_packed_bank_core.h"
#define B195_CAPS 0x30u
#define B195_BEGIN 0x31u
#define B195_DATA 0x32u
#define B195_FINISH 0x33u
#define B195_ABORT 0x34u
#define B195_DATA_BODY 159u
#define B195_PROOF_MS 180000u
#define B195_WRITE_MS 10000u
typedef struct {
    uint32_t crc,when;
    uint16_t nonce;
    uint8_t bank,valid;
} b195_proof;
typedef struct {
    b195_proof proof;
    uint32_t crc,last_ms;
    uint16_t nonce,next;
    uint8_t bank,active;
} b195_session;
typedef struct {
    /* classify: 0 all erased, 1 valid owned with fresh CRC, other locked */
    int (*classify)(void*,uint8_t,uint32_t*);
    int (*begin)(void*,uint8_t,uint16_t,uint32_t,int);
    int (*chunk)(void*,uint8_t,uint16_t,uint16_t,const uint8_t*);
    int (*finish)(void*,uint8_t,uint16_t,uint32_t);
    void (*abort)(void*,uint8_t);
    void *ctx;
} b195_backend;
static inline void b195_note_backup(b195_session*s,uint8_t bank,uint16_t nonce,uint32_t crc,uint32_t now){
    if(s&&!s->active&&bank<4u&&nonce){s->proof=(b195_proof){crc,now,nonce,bank,1u};}
}
static inline void b195_cancel(b195_session*s,const b195_backend*f){
    if(s->active&&f&&f->abort)f->abort(f->ctx,s->bank);
    s->active=0u;s->proof.valid=0u;
}
static inline void b195_tick(b195_session*s,const b195_backend*f,uint8_t idle,uint32_t now){
    if(s->proof.valid&&(uint32_t)(now-s->proof.when)>=B195_PROOF_MS)s->proof.valid=0u;
    if(s->active&&(!idle||(uint32_t)(now-s->last_ms)>=B195_WRITE_MS))b195_cancel(s,f);
}
static inline uint32_t b195_u32(const uint8_t*p){
    return (uint32_t)p[0]|(uint32_t)p[1]<<8u|(uint32_t)p[2]<<16u|(uint32_t)p[3]<<24u;
}
static inline int b195_unpack(const uint8_t*p,uint8_t*out){
    unsigned i=0u,j=0u;
    while(i<128u){
        unsigned k,n=128u-i;uint8_t mask=p[j++];
        if(n>7u)n=7u;
        if(mask>>n)return 0;
        for(k=0u;k<n;k++)out[i++]=(uint8_t)(p[j++]|(((mask>>k)&1u)<<7u));
    }
    return j==147u;
}
static inline int b195_receive(b195_session*s,const b195_backend*f,uint8_t idle,
                   uint8_t physical,uint32_t now,const uint8_t*p,size_t n,b183_answer*a){
    unsigned i,sum=0u;uint8_t op,bank,count,data[128];
    uint16_t nonce,index;uint32_t expected=0u,current=0u;int state,backed=0;
    if(!s||!p||!a||n<5u||p[0]!=0x7du||p[1]!=0x42u||p[2]!=0x42u||
       p[3]!=0x07u||p[4]<B195_CAPS||p[4]>B195_ABORT)return 0;
    *a=(b183_answer){0};a->op=p[4];a->status=B183_INVALID;
    b195_tick(s,f,idle,now);
    if(n<12u||n>B195_DATA_BODY)goto bad;
    for(i=0u;i<n;i++){if(p[i]>127u)goto bad;sum+=p[i];}
    op=p[4];bank=p[7];nonce=(uint16_t)(p[5]|((uint16_t)p[6]<<7u));
    index=(uint16_t)(p[8]|((uint16_t)p[9]<<7u));count=p[10];
    a->nonce=nonce;a->index=index;a->sector=bank;
    if((sum&127u)!=127u||!nonce||bank>=4u||
       (op==B195_CAPS?(bank||index):op==B195_DATA?index>=b186_blocks(bank):index!=0u))goto bad;
    if(op==B195_DATA){
        if(count!=0u||n!=B195_DATA_BODY||!b195_unpack(p+11u,data))goto bad;
    }else{
        if((op==B195_BEGIN?(count!=4u&&count!=10u):count!=0u)||n!=12u+2u*count)goto bad;
        for(i=0u;i<count;i++){
            if(p[11u+2u*i]>15u||p[12u+2u*i]>15u)goto bad;
            data[i]=(uint8_t)((p[11u+2u*i]<<4u)|p[12u+2u*i]);
        }
    }
    if(!f||!f->classify||!f->begin||!f->chunk||!f->finish||!f->abort||!idle){a->status=B183_LOCKED;goto stop;}
    if(op==B195_CAPS){if(s->active)goto bad;a->status=B183_OK;return 1;}
    if(op==B195_BEGIN){
        if(s->active)goto bad;
        if(!physical){a->status=B183_LOCKED;goto stop;}
        expected=b195_u32(data);
        state=f->classify(f->ctx,bank,&current);
        if(count==10u&&state==1&&s->proof.valid&&s->proof.bank==bank&&
           s->proof.nonce==(uint16_t)(data[8]|((uint16_t)data[9]<<8u))&&
           s->proof.crc==current&&current==b195_u32(data+4u))backed=1;
        if(!(backed||(count==4u&&state==0))){a->status=B183_LOCKED;goto stop;}
        s->proof.valid=0u; /* single-use, even if erase/program fails */
        if(f->begin(f->ctx,bank,nonce,expected,backed)){a->status=B183_IO;return 1;}
        s->bank=bank;s->nonce=nonce;s->crc=expected;s->next=0u;s->active=1u;s->last_ms=now;
        a->status=B183_ACCEPT;return 1;
    }
    if(!s->active||s->bank!=bank||s->nonce!=nonce){a->status=B186_SESSION;goto stop;}
    if(op==B195_ABORT){b195_cancel(s,f);a->status=B183_ACCEPT;return 1;}
    if(op==B195_DATA){
        if(index!=s->next){a->status=B186_SESSION;goto stop;}
        if(f->chunk(f->ctx,bank,nonce,index,data)){a->status=B183_IO;goto stop;}
        s->next++;s->last_ms=now;a->status=B183_ACCEPT;return 1;
    }
    if(s->next!=b186_blocks(bank)){a->status=B186_SESSION;goto stop;}
    if(f->finish(f->ctx,bank,nonce,s->crc)){a->status=B186_CRC;goto stop;}
    s->active=0u;a->status=B186_VERIFIED;return 1;
bad:
    a->status=B183_INVALID;
stop:
    b195_cancel(s,f);return 1;
}
#endif
