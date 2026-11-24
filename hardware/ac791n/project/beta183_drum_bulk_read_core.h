/* SPDX-License-Identifier: GPL-3.0-only
 * B183 EXPERIMENTAL / NONFLASHABLE: 128-byte BBD1 DRUM READ service core.
 *
 * New 0x06 namespace deliberately leaves legacy B126 0x05 CAPS/READ and
 * every 0x05 restore/write authorization 100% unchanged. 0x06 contains
 * only CAPS=0x20 and READ128=0x27. Cannot erase/program NOR.
 *
 * Request:  12-byte unframed 7-bit SysEx data (nibble count MUST be 0).
 * Response: 15 bytes CAPS or 271 bytes 128-byte READ128 reply
 *           (F0, header, nibble-encoded payload, CRC7, F7).
 * Sector 0..55, chunk 0..31, fixed 128B at 0x5A000..0x91FFF.
 *
 * No Jieli HAL dependency; native 0x06 USB hook and Tx buffer eligibility
 * MUST be audited separately before adding to a linked app. No current
 * FM-1_821 firmware can accept this protocol. DO NOT FLASH this source.
 */
#ifndef B183_BULK_DRUM_CORE_H
#define B183_BULK_DRUM_CORE_H
#include <stddef.h>
#include <stdint.h>

#define B183_BASE 0x0005A000u
#define B183_END  0x00092000u
#define B183_SECTOR_SIZE 4096u
#define B183_SECTORS 56u
#define B183_BLOCK 128u
#define B183_BLOCKS_PER_SECTOR 32u
#define B183_REQ_DATA_SIZE 12u
#define B183_CAPS_REPLY 15u
#define B183_READ_REPLY (15u+2u*B183_BLOCK)
#define B183_CAPS 0x20u
#define B183_READ128 0x27u
#define B183_ACK 0x60u
#define B183_OK 0u
#define B183_ACCEPT 1u
#define B183_LOCKED 2u
#define B183_IO 6u
#define B183_INVALID 7u

typedef struct {
    int (*read)(void*,uint32_t,uint8_t*,uint32_t);
    void *ctx;
} b183_read_backend;

typedef struct {
    uint16_t nonce,index;
    uint8_t op,sector,status,with_data;
    uint8_t data[B183_BLOCK];
} b183_answer;

#if B183_SECTORS*B183_SECTOR_SIZE != (B183_END-B183_BASE)
#error "B183 BBD1 region changed"
#endif
#if B183_BLOCKS_PER_SECTOR*B183_BLOCK != B183_SECTOR_SIZE
#error "B183 request geometry changed"
#endif
#if B183_READ_REPLY != 271u
#error "B183 reply format changed"
#endif

static int b183_receive(const b183_read_backend *backend,
                        uint8_t idle,uint8_t flash_ok,
                        const uint8_t *req,size_t size,b183_answer *a){
    unsigned i,sum=0u;
    uint16_t nonce,index;
    uint8_t op,sector;
    uint32_t addr;
    if(!req||!a||size<4u)return 0;
    if(req[0]!=0x7du||req[1]!=0x42u||
       req[2]!=0x42u||req[3]!=0x06u)return 0;
    a->op=0u;a->sector=0u;a->index=0u;
    a->nonce=0u;a->status=B183_INVALID;a->with_data=0u;
    if(size!=B183_REQ_DATA_SIZE)return 1; /* Invalid: do NOT read */
    for(i=0u;i<size;i++){
        if(req[i]>127u)return 1;
        sum+=req[i];
    }
    if((sum&127u)!=127u || req[10]!=0u)return 1;
    op=req[4];
    nonce=(uint16_t)(req[5]|((uint16_t)req[6]<<7u));
    sector=req[7];
    index=(uint16_t)(req[8]|((uint16_t)req[9]<<7u));
    a->op=op;a->nonce=nonce;a->sector=sector;a->index=index;
    if(nonce==0u || nonce>=16384u ||
       (op!=B183_CAPS && op!=B183_READ128) ||
       (op==B183_CAPS && (sector!=0u || index!=0u)) ||
       (op==B183_READ128 &&
        (sector>=B183_SECTORS || index>=B183_BLOCKS_PER_SECTOR))){
        return 1;
    }
    if(!idle || !flash_ok || !backend || !backend->read){
        a->status=B183_LOCKED;return 1;
    }
    if(op==B183_CAPS){
        a->status=B183_OK;return 1;
    }
    /* Overflow-safe region gate, zero possibility of escaped NOR sector. */
    addr=B183_BASE+(uint32_t)sector*B183_SECTOR_SIZE+
         (uint32_t)index*B183_BLOCK;
    if(addr<B183_BASE || addr+B183_BLOCK>B183_END){
        a->status=B183_INVALID;return 1;
    }
    if(backend->read(backend->ctx,addr,a->data,B183_BLOCK)!=0){
        a->status=B183_IO;return 1;
    }
    a->with_data=1u;a->status=B183_ACCEPT;
    return 1;
}

static size_t b183_reply(const b183_answer *a,uint8_t *out,size_t cap){
    unsigned i,sum=0u;
    size_t n;
    if(!a||!out)return 0u;
    n=a->with_data?B183_READ_REPLY:B183_CAPS_REPLY;
    if(cap<n)return 0u;
    out[0]=0xf0u;
    out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;out[4]=0x06u;
    out[5]=B183_ACK;out[6]=a->op;
    out[7]=(uint8_t)(a->nonce&127u);
    out[8]=(uint8_t)((a->nonce>>7u)&127u);
    out[9]=a->sector;
    out[10]=(uint8_t)(a->index&127u);
    out[11]=(uint8_t)((a->index>>7u)&127u);
    out[12]=a->status;
    if(a->with_data){
        for(i=0u;i<B183_BLOCK;i++){
            out[13u+i*2u]=(uint8_t)(a->data[i]>>4u);
            out[14u+i*2u]=(uint8_t)(a->data[i]&15u);
        }
    }
    for(i=1u;i<n-2u;i++)sum+=out[i];
    out[n-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[n-1u]=0xf7u;
    return n;
}
#endif
