/* SPDX-License-Identifier: GPL-3.0-only
 * B-BOY logical sound transport ABI v1 -- namespace 0x06.
 *
 * HARDWARE/GEOMETRY-INDEPENDENT WIRE CONTRACT. NO FLASH ADDRESSES.
 * v1 is READ-ONLY and deliberately rejects every write-phase opcode.
 * Physical pad number 01..16 is the ONLY routing identity. A sound name is
 * mutable display metadata (typically from the imported WAV filename).
 * Multiple pads may share a name, and names may say SNARE/HAT/KICK on ANY pad.
 * No firmware operation may infer a fixed drum type from a display label.
 * A future writer MUST add independently reviewed persistent staging,
 * journal/rollback and physically proven power-cut recovery. NEVER make
 * the existing app-tail flash sectors writable through this interface.
 *
 * Request (F0 and F7 stripped by USB HAL):
 *  7D 42 42 06 OP NONCE_LO NONCE_HI PAD IDX_LO IDX_HI LEN
 *  ... LEN bytes as 2 nibble values each ... CHECKSUM7
 * ACK (including F0 and F7):
 *  F0 7D 42 42 06 60 OP NONCE_LO NONCE_HI PAD IDX_LO IDX_HI
 *  STATUS [64 nibble digits of 32 data bytes] CHECKSUM7 F7
 *  Return metadata/data only with STATUS==ACCEPT.
 */
#ifndef BBOY_LOGICAL_SOUND_ABI_V1_H
#define BBOY_LOGICAL_SOUND_ABI_V1_H
#include <stddef.h>
#include <stdint.h>

#define BBLS_ABI_MAJOR 1u
#define BBLS_ABI_MINOR 0u
#define BBLS_PREFIX_0 0x7du
#define BBLS_PREFIX_1 0x42u
#define BBLS_PREFIX_2 0x42u
#define BBLS_NAMESPACE 0x06u
#define BBLS_HELLO 0x20u
#define BBLS_PAD_INFO 0x21u
#define BBLS_PAD_READ 0x22u
/* Reserved for future, SAFE staging implementation. Always reject in v1. */
#define BBLS_BEGIN_STAGE 0x30u
#define BBLS_STAGE_DATA 0x31u
#define BBLS_STAGE_VERIFY 0x32u
#define BBLS_STAGE_COMMIT 0x33u
#define BBLS_STAGE_ABORT 0x34u
#define BBLS_ACK 0x60u
#define BBLS_OK 0u
#define BBLS_ACCEPT 1u
#define BBLS_LOCKED 2u
#define BBLS_UNSUPPORTED 3u
#define BBLS_INVALID 4u
#define BBLS_IO 5u
#define BBLS_NOT_READY 6u
#define BBLS_PADS 16u
#define BBLS_CHUNK 32u
#define BBLS_REQUEST_BYTES 12u
#define BBLS_REPLY_NODATA 15u
#define BBLS_REPLY_WITHDATA 79u
#define BBLS_CAP_READ 0x01u
#define BBLS_CAP_STAGE_WRITE 0x02u
#define BBLS_CODEC_ULAW 1u

/* Metadata is stable, not a flash image. Original firmware build
 * fingerprint is only a label; it is NOT cryptographic attestation. */
typedef struct {
    uint8_t physical_key,voice,codec,flags;
    uint32_t bytes,rate_hz,capacity,crc32;
    uint8_t label[12]; /* display only; may be duplicated/truncated */
} bbls_pad_info;

typedef struct {
    /* Return 0 only for a VALIDATED mounted bank; no unmounted ROM
     * fallback or partially erased storage may pass. */
    int (*pad_info)(void*,uint8_t,bbls_pad_info*);
    /* Return 0 and copy exactly n valid audio bytes. */
    int (*pad_read)(void*,uint8_t,uint32_t,uint8_t*,uint32_t);
    void *ctx;
    const char *firmware_identity;
    uint8_t idle;
    uint8_t sample_abc_supported;
    uint8_t synth_dx7bass_supported;
} bbls_backend;

typedef struct {
    uint8_t op,key,status,with_data;
    uint16_t nonce,index;
    uint8_t data[BBLS_CHUNK];
} bbls_answer;

static void bbls_write32(uint8_t *out,uint32_t n){
    out[0]=(uint8_t)n;out[1]=(uint8_t)(n>>8u);
    out[2]=(uint8_t)(n>>16u);out[3]=(uint8_t)(n>>24u);
}
static int bbls_is_write(uint8_t op){
    return op>=BBLS_BEGIN_STAGE&&op<=BBLS_STAGE_ABORT;
}
static int bbls_receive(const bbls_backend*f,const uint8_t*p,size_t n,
                        bbls_answer*a){
    unsigned sum=0u,i;
    uint8_t op,key,count;
    uint16_t nonce,index;
    bbls_pad_info info;
    uint32_t start,remaining,to_read;
    if(!p||!a)return 0;
    if(n<4u||p[0]!=BBLS_PREFIX_0||p[1]!=BBLS_PREFIX_1||
       p[2]!=BBLS_PREFIX_2||p[3]!=BBLS_NAMESPACE)return 0;
    a->op=0u;a->key=0u;a->nonce=0u;a->index=0u;
    a->status=BBLS_INVALID;a->with_data=0u;
    for(i=0u;i<BBLS_CHUNK;i++)a->data[i]=0u;
    if(n!=BBLS_REQUEST_BYTES)return 1;
    for(i=0u;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
    if((sum&127u)!=127u)return 1;
    op=p[4];nonce=(uint16_t)p[5]|((uint16_t)p[6]<<7u);
    key=p[7];index=(uint16_t)p[8]|((uint16_t)p[9]<<7u);
    count=p[10];
    a->op=op;a->nonce=nonce;a->key=key;a->index=index;
    if(!nonce||count)return 1;
    /* Never interpret reserved write-phase frames as READ. Even when
     * unauthenticated/idle, no erase or program callback exists. */
    if(bbls_is_write(op)){
        a->status=BBLS_UNSUPPORTED;return 1;
    }
    if(!f||!f->firmware_identity){
        a->status=BBLS_NOT_READY;return 1;
    }
    if(op==BBLS_HELLO){
        if(key||index){a->status=BBLS_INVALID;return 1;}
        a->data[0]=BBLS_ABI_MAJOR;
        a->data[1]=BBLS_ABI_MINOR;
        a->data[2]=BBLS_PADS;
        a->data[3]=BBLS_CHUNK;
        a->data[4]=BBLS_CAP_READ; /* WRITES NEVER ADVERTISED */
        a->data[5]=BBLS_CODEC_ULAW;
        a->data[6]=1u; /* geometry/protocol revision, NOT NOR address */
        a->data[7]=0u;
        for(i=0u;i<16u;i++){
            uint8_t ch=(uint8_t)f->firmware_identity[i];
            a->data[8u+i]=ch;
            if(!ch)break;
        }
        a->data[24]=f->sample_abc_supported?1u:0u;
        a->data[25]=f->synth_dx7bass_supported?1u:0u;
        a->data[26]=1u; /* logical drum read supported */
        a->data[27]=0u; /* logical pad write NOT supported */
        a->status=BBLS_ACCEPT;a->with_data=1u;
        return 1;
    }
    if(op!=BBLS_PAD_INFO&&op!=BBLS_PAD_READ){
        a->status=BBLS_UNSUPPORTED;return 1;
    }
    if(key<1u||key>BBLS_PADS||(op==BBLS_PAD_INFO&&index)){
        a->status=BBLS_INVALID;return 1;
    }
    if(!f->idle||!f->pad_info){
        a->status=BBLS_LOCKED;return 1;
    }
    for(i=0u;i<sizeof(info);i++)((uint8_t*)&info)[i]=0u;
    if(f->pad_info(f->ctx,key,&info)!=0||
       info.physical_key!=key||info.voice>=BBLS_PADS||
       info.codec!=BBLS_CODEC_ULAW||!info.bytes||
       info.bytes>info.capacity||info.rate_hz<8000u||
       info.rate_hz>48000u){
        a->status=BBLS_NOT_READY;return 1;
    }
    if(op==BBLS_PAD_INFO){
        a->data[0]=key;a->data[1]=info.voice;
        a->data[2]=info.codec;a->data[3]=info.flags;
        bbls_write32(a->data+4u,info.bytes);
        bbls_write32(a->data+8u,info.rate_hz);
        bbls_write32(a->data+12u,info.capacity);
        bbls_write32(a->data+16u,info.crc32);
        for(i=0u;i<12u;i++)a->data[20u+i]=info.label[i];
        a->status=BBLS_ACCEPT;a->with_data=1u;return 1;
    }
    start=(uint32_t)index*BBLS_CHUNK;
    if(start>=info.bytes||!f->pad_read){
        a->status=BBLS_INVALID;return 1;
    }
    remaining=info.bytes-start;
    to_read=remaining<BBLS_CHUNK?remaining:BBLS_CHUNK;
    /* Padding in final reply is not part of the sound: host uses
     * PAD_INFO.bytes to trim, NEVER source padding to restore. */
    if(f->pad_read(f->ctx,key,start,a->data,to_read)!=0){
        a->status=BBLS_IO;return 1;
    }
    a->status=BBLS_ACCEPT;a->with_data=1u;return 1;
}
static size_t bbls_reply(const bbls_answer*a,uint8_t*out,size_t cap){
    unsigned sum=0u,i;size_t n;
    if(!a||!out)return 0u;
    n=a->with_data?BBLS_REPLY_WITHDATA:BBLS_REPLY_NODATA;
    if(cap<n)return 0u;
    out[0]=0xf0u;out[1]=BBLS_PREFIX_0;out[2]=BBLS_PREFIX_1;
    out[3]=BBLS_PREFIX_2;out[4]=BBLS_NAMESPACE;
    out[5]=BBLS_ACK;out[6]=a->op;
    out[7]=(uint8_t)(a->nonce&127u);
    out[8]=(uint8_t)((a->nonce>>7u)&127u);
    out[9]=a->key;out[10]=(uint8_t)(a->index&127u);
    out[11]=(uint8_t)((a->index>>7u)&127u);
    out[12]=a->status;
    if(a->with_data)for(i=0u;i<BBLS_CHUNK;i++){
        out[13u+2u*i]=(uint8_t)(a->data[i]>>4u);
        out[14u+2u*i]=(uint8_t)(a->data[i]&15u);
    }
    for(i=1u;i<n-2u;i++)sum+=out[i];
    out[n-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[n-1u]=0xf7u;
    return n;
}
#endif
