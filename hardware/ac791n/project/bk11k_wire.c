/* SPDX-License-Identifier: GPL-3.0-only
 * BK11J DX7 SysEx service core. Completely separate from BBX2 (0x03).
 * Firmware is write-locked in bk11i_bank_write.c and here.
 */
#include "bk11k_wire.h"
#include "bk11b_bank.h"
static uint32_t bk11j_crc(uint32_t c,const uint8_t *src,unsigned n){
    unsigned i,j;c=~c;
    for(i=0u;i<n;i++){c^=src[i];for(j=0u;j<8u;j++)c=(c>>1u)^(0xedb88320u&(0u-(c&1u)));}
    return ~c;
}
static void bk11j_stop(bk11j_receiver *r){
    bk11i_abort(&r->writer);r->phase=0u;r->used=0u;r->last_valid=0u;r->read_active=0u;
}
static int bk11j_eq32(const uint8_t *a,const uint8_t *b){
    unsigned i;uint8_t d=0u;for(i=0u;i<32u;i++)d|=(uint8_t)(a[i]^b[i]);return !d;
}
static int bk11j_simulation_allowed(const bk11i_flash *f){
#if defined(BK11K_PHYSICAL_BACKEND) && BK11K_PHYSICAL_BACKEND == 1
    return f && f->owner_certified==1 && f->base==0x000D9000u &&
           f->mapped && f->read && f->erase4k && f->program && f->invalidate_custom_playback;
#else
    (void)f;return 0;
#endif
}
static uint32_t bk11j_le32(const uint8_t *p){
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
int bk11j_receive(bk11j_receiver *r,const bk11i_flash *f,const bk11j_permission *perm,
                  const uint8_t *p,size_t n,bk11j_reply *a){
    uint8_t op,count,data[32]={0};unsigned i,sum=0u;uint16_t nonce,index;int rc;
    if(!r||!p||!a)return 0;
    if(n<4u||p[0]!=0x7du||p[1]!=0x42u||p[2]!=0x42u||p[3]!=0x04u)return 0;
    a->op=0u;a->status=BK11J_INVALID;a->nonce=0u;a->index=0u;a->with_data=0u;
    if(n<12u||n>BK11J_MAX_RX)return 1;
    op=p[4];nonce=(uint16_t)p[5]|((uint16_t)p[6]<<7u);
    index=(uint16_t)p[8]|((uint16_t)p[9]<<7u);count=p[10];
    a->op=op;a->nonce=nonce;a->index=index;
    if(op<BK11J_CAPS||op>BK11J_READ_END||p[7]!=0u||count>32u||
       n!=12u+(size_t)count*2u||
       (op==BK11J_BEGIN && count!=4u)||
       (op==BK11J_DATA && count!=32u)||
       (op!=BK11J_BEGIN && op!=BK11J_DATA && count!=0u)||
       (op!=BK11J_DATA && op!=BK11J_READ && index!=0u)||
       (op==BK11J_DATA && index>=BK11J_CHUNKS)||
       (op==BK11J_READ && index>=BK11J_CHUNKS))return 1;
    for(i=0u;i<n;i++){if(p[i]>127u)return 1;sum+=p[i];}
    if((sum&127u)!=127u)return 1;
    for(i=0u;i<count;i++){
        uint8_t hi=p[11u+2u*i],lo=p[12u+2u*i];
        if(hi>15u||lo>15u)return 1;
        data[i]=(uint8_t)((hi<<4u)|lo);
    }
    /* CAPS communicates the REAL state: 0x04 is understood, writes locked. */
    if(op==BK11J_CAPS){a->status=bk11j_simulation_allowed(f)?BK11J_OK:BK11J_LOCKED;return 1;}
    if(op==BK11J_ABORT){
        if((r->phase==1u && nonce!=r->nonce)||
           (r->read_active && nonce!=r->read_nonce)){
            a->status=BK11J_SESSION;return 1;
        }
        bk11j_stop(r);a->status=BK11J_ACCEPT;return 1;
    }
    if(op==BK11J_BEGIN){
        /* Lost BEGIN acknowledgement is safe to retry BEFORE any DATA.
         * A later BEGIN must NEVER re-erase an in-progress transaction. */
        if(r->phase==1u){
            a->status=(nonce==r->nonce && r->next_chunk==0u &&
                       bk11j_le32(data)==r->writer.expected_crc)?BK11J_ACCEPT:BK11J_BUSY;
            return 1;
        }
        if(r->read_active){a->status=BK11J_BUSY;return 1;}
        bk11j_stop(r);
        if(!bk11j_simulation_allowed(f)||!perm||!perm->idle||!perm->device_confirmed||
           !perm->mac_backup_verified||!perm->mac_explicit_replace){
            a->status=BK11J_LOCKED;return 1;
        }
        rc=bk11i_begin(&r->writer,f,bk11j_le32(data),perm->idle,
                       perm->device_confirmed,perm->mac_backup_verified,perm->mac_explicit_replace);
        if(rc!=BK11I_OK){a->status=rc==BK11I_LOCKED?BK11J_LOCKED:BK11J_IO;return 1;}
        r->bank=*f;r->nonce=nonce;r->phase=1u;r->next_chunk=0u;
        a->status=BK11J_ACCEPT;return 1;
    }
    if(op==BK11J_DATA){
        if(r->phase!=1u||nonce!=r->nonce){a->status=BK11J_SESSION;return 1;}
        if(r->last_valid && index==r->last_chunk){
            a->status=bk11j_eq32(data,r->last_data)?BK11J_ACCEPT:BK11J_CRC;
            return 1;
        }
        if(index!=r->next_chunk){a->status=BK11J_ORDER;return 1;}
        for(i=0u;i<32u;i++)r->page[(index%8u)*32u+i]=data[i];
        if((index%8u)==7u){
            rc=bk11i_page(&r->writer,index/8u,r->page);
            if(rc!=BK11I_OK){bk11j_stop(r);a->status=BK11J_IO;return 1;}
        }
        r->last_valid=1u;r->last_chunk=index;
        for(i=0u;i<32u;i++)r->last_data[i]=data[i];
        r->next_chunk++;
        a->status=BK11J_ACCEPT;return 1;
    }
    if(op==BK11J_VERIFY){
        if(r->phase!=1u||nonce!=r->nonce){a->status=BK11J_SESSION;return 1;}
        if(r->next_chunk!=BK11J_CHUNKS){a->status=BK11J_ORDER;return 1;}
        rc=bk11i_verify(&r->writer);
        bk11j_stop(r);
        r->backup_proven=0u;
        a->status=rc==BK11I_OK?BK11J_VERIFIED:(rc==BK11I_CORRUPT?BK11J_CRC:BK11J_IO);
        return 1;
    }
    if(op==BK11J_READ_BEGIN){
        if(r->read_active){
            a->status=(nonce==r->read_nonce && r->read_next==0u)?BK11J_ACCEPT:BK11J_BUSY;
            return 1;
        }
        if(!bk11j_simulation_allowed(f)||!perm||!perm->idle){a->status=BK11J_LOCKED;return 1;}
        if(r->phase==1u){a->status=BK11J_BUSY;return 1;}
        {
            bk11b_bank check;uint8_t part[32];unsigned j;
            if(bk11b_bank_validate(f->mapped,BK11I_BYTES,&check)!=0){a->status=BK11J_MISSING;return 1;}
            for(i=0u;i<BK11J_CHUNKS;i++){
                if(f->read(f->context,f->base+i*32u,part,32u)!=0){a->status=BK11J_IO;return 1;}
                for(j=0u;j<32u;j++)if(part[j]!=f->mapped[i*32u+j]){a->status=BK11J_CRC;return 1;}
            }
        }
        r->bank=*f;r->read_active=1u;r->read_nonce=nonce;r->read_next=0u;
        r->read_crc=0u;r->read_expected=bk11j_crc(0u,f->mapped,BK11I_BYTES);
        a->status=BK11J_ACCEPT;return 1;
    }
    if(op==BK11J_READ){
        if(!r->read_active||nonce!=r->read_nonce){a->status=BK11J_SESSION;return 1;}
        /* Lost READ ACK: allow the immediately previous chunk to be
         * resent, without advancing stream CRC or stream offset twice. */
        if(r->read_next>0u && index==r->read_next-1u){
            if(r->bank.read(r->bank.context,r->bank.base+index*32u,a->data,32u)!=0){
                r->read_active=0u;a->status=BK11J_IO;return 1;
            }
            a->with_data=1u;a->status=BK11J_ACCEPT;return 1;
        }
        if(index!=r->read_next){a->status=BK11J_ORDER;return 1;}
        if(r->bank.read(r->bank.context,r->bank.base+index*32u,a->data,32u)!=0){
            r->read_active=0u;a->status=BK11J_IO;return 1;
        }
        r->read_crc=bk11j_crc(r->read_crc,a->data,32u);
        r->read_next++;a->with_data=1u;a->status=BK11J_ACCEPT;return 1;
    }
    if(op==BK11J_READ_END){
        if(!r->read_active||nonce!=r->read_nonce){a->status=BK11J_SESSION;return 1;}
        a->status=(r->read_next==BK11J_CHUNKS && r->read_crc==r->read_expected)?BK11J_VERIFIED:BK11J_CRC;
        r->backup_proven=(a->status==BK11J_VERIFIED)?1u:0u;
        r->read_active=0u;return 1;
    }
    return 1;
}
size_t bk11j_encode_reply(const bk11j_reply *a,uint8_t *out,size_t cap){
    unsigned i,sum=0u;size_t n;
    if(!a||!out)return 0u;
    n=a->with_data?BK11J_MAX_TX:15u;
    if(cap<n)return 0u;
    out[0]=0xf0u;out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;out[4]=0x04u;
    out[5]=0x60u;out[6]=a->op;out[7]=(uint8_t)(a->nonce&127u);
    out[8]=(uint8_t)((a->nonce>>7u)&127u);out[9]=0u;
    out[10]=(uint8_t)(a->index&127u);out[11]=(uint8_t)((a->index>>7u)&127u);
    out[12]=a->status;
    if(a->with_data){
        for(i=0u;i<32u;i++){out[13u+i*2u]=(uint8_t)(a->data[i]>>4u);out[14u+i*2u]=(uint8_t)(a->data[i]&15u);}
    }
    for(i=1u;i<n-2u;i++)sum+=out[i];
    out[n-2u]=(uint8_t)((127u-(sum&127u))&127u);out[n-1u]=0xf7u;
    return n;
}
