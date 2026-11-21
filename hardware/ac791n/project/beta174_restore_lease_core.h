/* SPDX-License-Identifier: GPL-3.0-only
 * B170 — strict one-gesture exact-plan restore lease, HAL-FREE C CORE.
 *
 * This is real device-enforceable logic, not a host capability flag.
 * Physical HOME+SELECT is provided ONLY by the FM1 hardware adapter.
 * Not a replacement for the legacy NOR ownership, old-bank CRC,
 * HAL erase/program, post-write CRC, authenticated backup or readback.
 *
 * B170 frames are a DIFFERENT USB namespace 0x06. No existing service
 * changes without its own new, reviewed firmware adapter.
 *
 * DANGER: BBD1 and sample/DX7 NOR writes are ONE-COPY, non-atomic.
 * Interrupted firmware writes may leave an unbootable app. SOURCE
 * REVIEW ONLY, never represents a hardware update permission.
 */
#ifndef B174_RESTORE_LEASE_CORE_H
#define B174_RESTORE_LEASE_CORE_H
#include <stdint.h>
#include <stddef.h>

#define B170_ITEMS 20u
#define B170_ITEM_BYTES 12u
#define B170_ABSOLUTE_MS 3600000u
#define B170_IDLE_MS 120000u
#define B170_S03 0x03u
#define B170_S04 0x04u
#define B170_S05 0x05u
#define B170_CAPS 0x40u
#define B170_START 0x41u
#define B170_ITEM 0x42u
#define B170_ARM 0x43u
#define B170_NEXT 0x44u
#define B170_ABORT 0x45u
#define B170_STATUS 0x46u
#define B170_NONE 0u
#define B170_PREPARE 1u
#define B170_ARMED 2u
#define B170_ACTIVE 3u
#define B170_COMMITTED 4u
#define B170_VERIFIED 5u
#define B170_DONE 6u
#define B170_REVOKED 7u
#define B170_OK 0u
#define B170_ACCEPT 1u
#define B170_LOCKED 2u
#define B170_INVALID 3u
#define B170_ORDER 4u
#define B170_CRC 5u
#define B170_EXPIRED 6u
#define B170_BUSY 7u

typedef struct {
    uint32_t begin_crc;
    uint32_t after_crc;
    uint8_t service,slot,begin_op,reserved;
} b170_item;
typedef struct {
    b170_item plan[B170_ITEMS];
    uint32_t expected_manifest_crc;
    uint32_t actual_manifest_crc;
    uint32_t start_ms,last_ms;
    uint16_t nonce,write_nonce;
    uint8_t count,loaded,index,phase,committed;
} b170_lease;

static __attribute__((minsize)) uint32_t b170_crc32(uint32_t initial,const uint8_t *p,unsigned n){
    uint32_t c=~initial;unsigned i,j;
    for(i=0u;i<n;i++){
        c^=p[i];
        for(j=0u;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));
    }
    return ~c;
}
static __attribute__((minsize)) uint32_t b170_u32(const uint8_t*p){
    return (uint32_t)p[0]|((uint32_t)p[1]<<8u)|
           ((uint32_t)p[2]<<16u)|((uint32_t)p[3]<<24u);
}
static __attribute__((noinline,minsize)) void b170_revoke(b170_lease*r){
    if(!r)return;
    r->phase=B170_REVOKED;
    r->count=0u;r->loaded=0u;r->nonce=0u;r->write_nonce=0u;
}
static __attribute__((minsize)) int b170_expired(b170_lease*r,uint32_t now){
    if(!r)return 1;
    if(r->phase>=B170_ARMED&&r->phase<=B170_VERIFIED){
        /* Difference arithmetic is uint32 wrap-safe for <=1h windows. */
        if((uint32_t)(now-r->start_ms)>=B170_ABSOLUTE_MS ||
           (uint32_t)(now-r->last_ms)>=B170_IDLE_MS){
            b170_revoke(r);return 1;
        }
    }
    return r->phase==B170_REVOKED;
}
static __attribute__((minsize)) int b170_item_ok(const b170_item*x){
    if(!x||x->reserved)return 0;
    if(x->service==B170_S03)
        return x->slot<3u &&
               (x->begin_op==0x21u||x->begin_op==0x29u) &&
               x->after_crc==x->begin_crc;
    if(x->service==B170_S04)
        return x->slot==0u&&x->begin_op==0x31u &&
               x->after_crc==x->begin_crc;
    if(x->service==B170_S05)
        return x->slot>=1u&&x->slot<=16u&&x->begin_op==0x21u &&
               x->begin_crc!=x->after_crc;
    return 0;
}
static __attribute__((minsize)) int b170_order_ok(const b170_item*a,const b170_item*b){
    if(a->service>b->service)return 0;
    if(a->service==b->service&&a->slot>=b->slot)return 0;
    return 1;
}
static __attribute__((minsize)) uint8_t b170_start(b170_lease*r,uint16_t nonce,uint8_t count,
                          uint32_t manifest_crc,uint32_t now,uint8_t idle){
    if(!r||!idle||!nonce||count==0u||count>B170_ITEMS)return B170_LOCKED;
    /* Expired sessions must be reusable after a fresh physical ARM,
     * but no START may reset a *currently* active transaction. */
    if(r->phase>=B170_ARMED&&r->phase<=B170_VERIFIED)
        (void)b170_expired(r,now);
    if(r->phase>=B170_ARMED&&r->phase<=B170_VERIFIED)return B170_BUSY;
    if(r->phase==B170_DONE||r->phase==B170_PREPARE||r->phase==B170_REVOKED)
        {unsigned i;for(i=0;i<B170_ITEMS;i++)r->plan[i]=(b170_item){0};}
    r->phase=B170_PREPARE;
    r->count=count;r->loaded=0u;r->index=0u;r->committed=0u;
    r->nonce=nonce;r->write_nonce=0u;
    r->expected_manifest_crc=manifest_crc;
    r->actual_manifest_crc=0u;
    r->start_ms=now;r->last_ms=now;
    return B170_ACCEPT;
}
static __attribute__((minsize)) uint8_t b170_append(b170_lease*r,uint16_t nonce,uint8_t index,
                           const uint8_t data[B170_ITEM_BYTES],
                           uint32_t now,uint8_t idle){
    b170_item x;
    if(!r||!idle||r->phase!=B170_PREPARE||nonce!=r->nonce ||
       !data||index!=r->loaded||index>=r->count)return B170_ORDER;
    x.service=data[0];x.slot=data[1];x.begin_op=data[2];x.reserved=data[3];
    x.begin_crc=b170_u32(data+4u);x.after_crc=b170_u32(data+8u);
    if(!b170_item_ok(&x)||
       (index>0u&&!b170_order_ok(&r->plan[index-1u],&x))||
       /* All changed pads share a SINGLE physical BBD1. An earlier
        * pad's verified new bank CRC must be the next pad's old CRC. */
       (index>0u&&x.service==B170_S05 &&
        r->plan[index-1u].service==B170_S05 &&
        x.begin_crc!=r->plan[index-1u].after_crc)){
        b170_revoke(r);return B170_INVALID;
    }
    r->plan[index]=x;r->loaded++;
    r->actual_manifest_crc=b170_crc32(r->actual_manifest_crc,data,12u);
    r->last_ms=now;
    return B170_ACCEPT;
}
static __attribute__((minsize)) uint8_t b170_arm(b170_lease*r,uint16_t nonce,uint32_t now,
                        uint8_t idle,uint8_t home,uint8_t real_home_select){
    if(!r||r->phase!=B170_PREPARE||nonce!=r->nonce ||
       r->loaded!=r->count)return B170_ORDER;
    if(!idle||!home||!real_home_select)return B170_LOCKED;
    if(r->expected_manifest_crc!=r->actual_manifest_crc){
        b170_revoke(r);return B170_CRC;
    }
    /* ONE real hardware chord authorises this exact device-held manifest. */
    r->phase=B170_ARMED;r->start_ms=now;r->last_ms=now;
    return B170_ACCEPT;
}
static __attribute__((minsize)) int b170_probe(b170_lease*r,uint8_t service,uint8_t slot,
                      uint8_t op,uint32_t crc,uint32_t now,
                      uint8_t idle,uint8_t home){
    b170_item*x;
    if(!r||b170_expired(r,now)||r->phase!=B170_ARMED||
       !idle||!home||r->index>=r->count)return 0;
    x=&r->plan[r->index];
    return x->service==service&&x->slot==slot&&
           x->begin_op==op&&x->begin_crc==crc;
}
static __attribute__((minsize)) uint8_t b170_accepted(b170_lease*r,uint8_t service,uint8_t slot,
                             uint8_t op,uint32_t crc,uint16_t nonce,
                             uint32_t now){
    if(!nonce||!b170_probe(r,service,slot,op,crc,now,1u,1u)){
        if(r&&r->phase==B170_ARMED)b170_revoke(r);
        return B170_LOCKED;
    }
    r->phase=B170_ACTIVE;r->write_nonce=nonce;r->committed=0u;
    r->last_ms=now;return B170_ACCEPT;
}
static __attribute__((minsize)) void b170_activity(b170_lease*r,uint8_t service,uint16_t nonce,
                          uint32_t now,uint8_t idle,uint8_t home){
    if(!r||(r->phase!=B170_ACTIVE&&r->phase!=B170_COMMITTED))return;
    if(!idle||!home||b170_expired(r,now)||
       r->plan[r->index].service!=service||r->write_nonce!=nonce){
        b170_revoke(r);return;
    }
    r->last_ms=now;
}
static __attribute__((minsize)) void b170_observe_commit(b170_lease*r,uint8_t service,
                                uint16_t nonce,uint32_t now,
                                uint8_t hw_verified){
    if(!r||r->phase!=B170_ACTIVE||r->plan[r->index].service!=service ||
       r->write_nonce!=nonce||!hw_verified||b170_expired(r,now)){
        if(r&&r->phase==B170_ACTIVE)b170_revoke(r);
        return;
    }
    r->last_ms=now;
    r->phase=(service==B170_S05)?B170_VERIFIED:B170_COMMITTED;
}
static __attribute__((minsize)) void b170_observe_readback(b170_lease*r,uint8_t service,
                                  uint32_t now,uint8_t hw_verified){
    if(!r||r->phase!=B170_COMMITTED||
       r->plan[r->index].service!=service || !hw_verified||
       b170_expired(r,now)){
        if(r&&r->phase==B170_COMMITTED)b170_revoke(r);
        return;
    }
    r->phase=B170_VERIFIED;r->last_ms=now;
}
/* Drum post-VERIFY host readback can involve thousands of 32B frames.
 * Refresh ONLY while the device itself accepts physical READ packets;
 * an unverified host progress/status claim never extends this lease. */
static __attribute__((minsize)) void b170_drum_read_progress(b170_lease*r,uint32_t now,
                                   uint8_t idle,uint8_t home){
    if(!r||r->phase!=B170_VERIFIED||
       r->plan[r->index].service!=B170_S05)return;
    if(!idle||!home||b170_expired(r,now)){
        b170_revoke(r);return;
    }
    r->last_ms=now;
}
static __attribute__((minsize)) uint8_t b170_next(b170_lease*r,uint16_t nonce,
                         uint32_t after_crc,uint32_t now,
                         uint8_t idle,uint8_t home){
    if(!r||r->phase!=B170_VERIFIED||r->nonce!=nonce)return B170_ORDER;
    if(!idle||!home||b170_expired(r,now)){b170_revoke(r);return B170_LOCKED;}
    if(r->plan[r->index].after_crc!=after_crc){
        b170_revoke(r);return B170_CRC;
    }
    r->index++;r->write_nonce=0u;r->last_ms=now;
    if(r->index==r->count){
        r->phase=B170_DONE;r->nonce=0u;
    }else r->phase=B170_ARMED;
    return B170_ACCEPT;
}
#endif
