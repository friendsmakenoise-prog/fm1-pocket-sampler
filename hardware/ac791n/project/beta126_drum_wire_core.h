/* SPDX-License-Identifier: GPL-3.0-only
 * B-BOY Beta126: BBD1 single-physical-pad USB 0x05 wire transaction core.
 *
 * Only the selected pad's fixed audio sectors and two metadata sectors
 * can ever pass the address gate. Full-4KiB old/new CRC32, nonce, physical
 * permission, ordered 32-byte frames and verified readback are REQUIRED.
 * NO HAL is linked here; the firmware adapter decides physical authority.
 *
 * IMPORTANT: app-tail writes are NOT power-loss atomic. All interrupted
 * complete-sector states of the test pad were boot-CRC-invalid. This core
 * must NOT be mistaken for an approved firmware or independent recovery.
 */
#ifndef B126_DRUM_CORE_H
#define B126_DRUM_CORE_H
#include <stddef.h>
#include <stdint.h>

#define B126_BASE 0x0005A000u
#define B126_END  0x00092000u
#define B126_SECTOR 4096u
#define B126_COUNT 56u
#define B126_CHUNK 32u
#define B126_PER_SECTOR 128u
#define B126_CAPS 0x20u
#define B126_BEGIN 0x21u
#define B126_SELECT 0x22u
#define B126_DATA 0x23u
#define B126_SEAL 0x24u
#define B126_VERIFY 0x25u
#define B126_ABORT 0x26u
#define B126_READ 0x27u

#define B126_OK 0u
#define B126_ACCEPT 1u
#define B126_LOCKED 2u
#define B126_BUSY 3u
#define B126_ORDER 4u
#define B126_CRC 5u
#define B126_IO 6u
#define B126_INVALID 7u
#define B126_SESSION 8u
#define B126_VERIFIED 9u
#define B126_FRAME_MAX 76u
#define B126_REPLY_MAX 79u

typedef struct {
    int (*read)(void*,uint32_t,uint8_t*,uint32_t);
    int (*erase)(void*,uint32_t);
    int (*program)(void*,uint32_t,const uint8_t*,uint32_t);
    /* Must validate old BBD1 and CRC32 entire image; fail if remount unsafe. */
    int (*current_bank)(void*,uint32_t);
    /* Must verify completed bank, both JLFS CRC16 and remount ROM/XIP. */
    int (*final_bank)(void*);
    /* Switch drum playback to original immutable ROM before FIRST erase. */
    void (*unmount)(void*);
    void *ctx;
    uint8_t may_write; /* Set ONLY by separately verified physical adapter. */
} b126_backend;

typedef struct {
    uint16_t nonce,next;
    uint32_t expect,previous_crc,begin_bank_crc;
    uint8_t key,sector,last_audio,mode,meta0,meta1,has_audio;
    uint8_t last_valid,sealed_valid,sealed_sector;
    uint8_t last_data[B126_CHUNK];
    uint8_t last_index;
} b126_receiver;

typedef struct {
    uint16_t nonce,index;
    uint8_t op,sector,status,with_data;
    uint8_t data[B126_CHUNK];
} b126_answer;

static uint32_t b126_crc32(uint32_t initial,const uint8_t *p,unsigned n){
    uint32_t c=~initial;unsigned i,j;
    for(i=0u;i<n;i++){
        c^=p[i];
        for(j=0u;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));
    }
    return ~c;
}
static uint32_t b126_le32(const uint8_t *b){
    return (uint32_t)b[0]|((uint32_t)b[1]<<8u)|
           ((uint32_t)b[2]<<16u)|((uint32_t)b[3]<<24u);
}
static int b126_allowed(uint8_t key,uint8_t sector){
    static const uint8_t counts[16]={
        2,3,2,4,1,3,2,2,5,2,2,3,13,6,2,2};
    static const uint8_t voices[16]={
        7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15};
    unsigned i,at=2u,voice;
    if(key<1u||key>16u||sector>=B126_COUNT)return 0;
    if(sector<2u)return 1;
    voice=voices[key-1u];
    for(i=0u;i<16u;i++){
        if(i==voice)return (unsigned)sector>=at&&
                           (unsigned)sector<at+counts[i];
        at+=counts[i];
    }
    return 0;
}
static int b126_sector_crc(const b126_backend*f,uint8_t sector,
                           uint32_t *result){
    uint8_t tmp[32];uint32_t c=0u;unsigned i;
    if(!f||!f->read||sector>=B126_COUNT||!result)return -1;
    for(i=0u;i<B126_PER_SECTOR;i++){
        if(f->read(f->ctx,B126_BASE+(uint32_t)sector*4096u+i*32u,
                   tmp,32u)!=0)return -1;
        c=b126_crc32(c,tmp,32u);
    }
    *result=c;
    return 0;
}
static void b126_halt(b126_receiver*r){
    r->mode=0u;r->sector=255u;r->next=0u;r->last_valid=0u;
}
static int b126_accept_sector(b126_receiver*r,uint8_t sector){
    if(!b126_allowed(r->key,sector))return 0;
    if(sector>=2u)return !r->meta0&&!r->meta1 &&
        (r->last_audio==255u || sector>r->last_audio);
    if(sector==0u)return !r->meta0 && !r->meta1 && r->has_audio;
    return r->meta0&&!r->meta1;
}
static int b126_equal(const uint8_t*a,const uint8_t*b,unsigned n){
    unsigned i;uint8_t diff=0u;
    for(i=0u;i<n;i++)diff|=(uint8_t)(a[i]^b[i]);
    return diff==0u;
}
/* Wire input strips F0/F7 exactly like existing 0x03/0x04 handlers.
 * Every accepted DATA frame is one 32-byte physical program operation.
 * No retransmit may change bytes of an already written chunk. */
static int b126_receive(b126_receiver*r,const b126_backend*f,
                        uint8_t idle,uint8_t physical_confirmation,
                        const uint8_t*p,size_t n,b126_answer*a){
    uint8_t op,sector,count,raw[32];uint16_t nonce,index;
    unsigned i,sum=0u;uint32_t crc,old_crc,new_crc;int rc;
    if(!r||!a||!p)return 0;
    if(n<4u||p[0]!=0x7du||p[1]!=0x42u||
       p[2]!=0x42u||p[3]!=0x05u)return 0;
    a->op=0u;a->nonce=0u;a->index=0u;a->sector=0u;
    a->status=B126_INVALID;a->with_data=0u;
    if(n<12u||n>B126_FRAME_MAX)return 1;
    op=p[4];nonce=(uint16_t)p[5]|((uint16_t)p[6]<<7u);
    sector=p[7];index=(uint16_t)p[8]|((uint16_t)p[9]<<7u);count=p[10];
    a->op=op;a->nonce=nonce;a->sector=sector;a->index=index;
    if(count>32u||n!=12u+(size_t)count*2u||
       (op!=B126_BEGIN&&op!=B126_SELECT&&op!=B126_DATA&&count!=0u)||
       (op==B126_BEGIN&&count!=4u)||
       (op==B126_SELECT&&count!=8u)||
       (op==B126_DATA&&count!=32u)||
       (op!=B126_READ&&op!=B126_DATA&&index!=0u)||
       ((op==B126_READ||op==B126_DATA)&&index>=128u)||
       op<B126_CAPS||op>B126_READ)return 1;
    for(i=0u;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
    if((sum&127u)!=127u)return 1;
    for(i=0u;i<count;i++){
        if(p[11u+i*2u]>15u||p[12u+i*2u]>15u)return 1;
        raw[i]=(uint8_t)((p[11u+i*2u]<<4u)|p[12u+i*2u]);
    }
    if(op==B126_CAPS){a->status=B126_OK;return 1;}
    if(op==B126_READ){
        if(!f||!f->read||sector>=B126_COUNT||r->mode!=0u||!idle){
            a->status=B126_LOCKED;return 1;
        }
        rc=f->read(f->ctx,B126_BASE+(uint32_t)sector*4096u+
                    (uint32_t)index*32u,a->data,32u);
        a->with_data=(rc==0);
        a->status=(rc==0)?B126_ACCEPT:B126_IO;
        return 1;
    }
    if(op==B126_ABORT){
        if(r->mode!=0u && r->nonce!=nonce){
            a->status=B126_SESSION;return 1;
        }
        b126_halt(r);a->status=B126_ACCEPT;return 1;
    }
    if(op==B126_BEGIN){
        if(sector<1u||sector>16u){a->status=B126_INVALID;return 1;}
        if(r->mode==1u && r->nonce==nonce && r->key==sector &&
           !r->has_audio && !r->meta0 && !r->meta1 &&
           b126_le32(raw)==r->begin_bank_crc){
            a->status=B126_ACCEPT;return 1; /* lost BEGIN ACK */
        }
        if(r->mode!=0u){a->status=B126_BUSY;return 1;}
        if(!f||!f->may_write||!f->read||!f->erase||!f->program||
           !f->current_bank||!f->final_bank||!f->unmount||
           !idle||!physical_confirmation){
            a->status=B126_LOCKED;return 1;
        }
        crc=b126_le32(raw);
        if(f->current_bank(f->ctx,crc)!=0){a->status=B126_CRC;return 1;}
        r->nonce=nonce;r->key=sector;r->mode=1u;r->begin_bank_crc=crc;
        r->sector=255u;r->last_audio=255u;r->meta0=0u;r->meta1=0u;
        r->has_audio=0u;r->last_valid=0u;r->sealed_valid=0u;
        f->unmount(f->ctx);
        a->status=B126_ACCEPT;return 1;
    }
    if(r->mode==0u||r->nonce!=nonce){
        a->status=B126_SESSION;return 1;
    }
    if(r->mode==3u){a->status=B126_LOCKED;return 1;}
    if(op==B126_SELECT){
        old_crc=b126_le32(raw);new_crc=b126_le32(raw+4u);
        if(r->mode==2u && r->next==0u && r->sector==sector &&
           r->previous_crc==old_crc && r->expect==new_crc){
            a->status=B126_ACCEPT;return 1; /* lost erase ACK; never erase twice */
        }
        if(r->mode!=1u){a->status=B126_ORDER;return 1;}
        if(!idle||!b126_accept_sector(r,sector)){
            a->status=B126_LOCKED;return 1;
        }
        if(b126_sector_crc(f,sector,&crc)!=0){
            a->status=B126_IO;return 1;
        }
        if(crc!=old_crc||old_crc==new_crc){a->status=B126_CRC;return 1;}
        /* This is the irreversible ERASE, only after raw old-sector match. */
        r->mode=3u; /* Any failed erase leaves locked/dangerous state. */
        if(f->erase(f->ctx,B126_BASE+(uint32_t)sector*4096u)!=0){
            a->status=B126_IO;return 1;
        }
        r->mode=2u;r->sector=sector;r->next=0u;
        r->expect=new_crc;r->previous_crc=old_crc;
        r->last_valid=0u;r->sealed_valid=0u;
        a->status=B126_ACCEPT;return 1;
    }
    if(op==B126_DATA){
        if(r->mode!=2u||sector!=r->sector){
            a->status=B126_ORDER;return 1;
        }
        if(r->last_valid&&index==r->last_index){
            a->status=b126_equal(r->last_data,raw,32u)?B126_ACCEPT:B126_CRC;
            return 1;
        }
        if(index!=r->next){a->status=B126_ORDER;return 1;}
        /* Fixed, sector-confined, one-page-contained 32-byte writes. */
        if(!idle || f->program(f->ctx,B126_BASE+(uint32_t)sector*4096u+
                    (uint32_t)index*32u,raw,32u)!=0){
            r->mode=3u;a->status=B126_IO;return 1;
        }
        r->last_valid=1u;r->last_index=(uint8_t)index;
        for(i=0u;i<32u;i++)r->last_data[i]=raw[i];
        r->next++;
        a->status=B126_ACCEPT;return 1;
    }
    if(op==B126_SEAL){
        if(r->mode==1u&&r->sealed_valid&&sector==r->sealed_sector){
            a->status=B126_VERIFIED;return 1; /* lost SEAL ACK, no erase */
        }
        if(r->mode!=2u||r->next!=B126_PER_SECTOR||
           sector!=r->sector){
            a->status=B126_ORDER;return 1;
        }
        if(b126_sector_crc(f,sector,&crc)!=0||crc!=r->expect){
            r->mode=3u;a->status=B126_CRC;return 1;
        }
        if(sector>=2u){r->has_audio=1u;r->last_audio=sector;}
        else if(sector==0u)r->meta0=1u;
        else r->meta1=1u;
        r->mode=1u;r->sector=255u;r->last_valid=0u;
        r->sealed_valid=1u;r->sealed_sector=sector;
        a->status=B126_VERIFIED;return 1;
    }
    if(op==B126_VERIFY){
        if(r->mode!=1u||!r->meta0||!r->meta1||!r->has_audio||
           !idle){
            a->status=B126_ORDER;return 1;
        }
        /* This callback must prove BN25+BBD1 and BOTH original JLFS CRC16
         * values; only then mount new bank. Never call on incomplete data. */
        if(f->final_bank(f->ctx)!=0){
            r->mode=3u;a->status=B126_CRC;return 1;
        }
        b126_halt(r);a->status=B126_VERIFIED;return 1;
    }
    a->status=B126_ORDER;
    return 1;
}
static size_t b126_reply(const b126_answer*a,uint8_t*out,size_t cap){
    unsigned i,sum=0u;size_t n;
    if(!a||!out)return 0u;
    n=a->with_data?B126_REPLY_MAX:15u;
    if(cap<n)return 0u;
    out[0]=0xf0u;out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;out[4]=0x05u;
    out[5]=0x60u;out[6]=a->op;
    out[7]=(uint8_t)(a->nonce&127u);
    out[8]=(uint8_t)((a->nonce>>7u)&127u);
    out[9]=a->sector;
    out[10]=(uint8_t)(a->index&127u);
    out[11]=(uint8_t)((a->index>>7u)&127u);
    out[12]=a->status;
    if(a->with_data){
        for(i=0u;i<32u;i++){
            out[13u+i*2u]=a->data[i]>>4u;
            out[14u+i*2u]=a->data[i]&15u;
        }
    }
    for(i=1u;i<n-2u;i++)sum+=out[i];
    out[n-2u]=(uint8_t)((127u-(sum&127u))&127u);
    out[n-1u]=0xf7u;
    return n;
}
#endif
