/* SPDX-License-Identifier: GPL-3.0-only. Host-auditable single-copy stage BF. */
#include "stagebf_onecopy.h"
#define BF_MAGIC "BBF1"
static void put32(uint8_t *p,uint32_t n){p[0]=(uint8_t)n;p[1]=(uint8_t)(n>>8);p[2]=(uint8_t)(n>>16);p[3]=(uint8_t)(n>>24);}
static uint32_t get32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
uint32_t bf_address(uint8_t slot){return slot<BF_SLOTS?BF_BASE+(uint32_t)slot*BF_SLOT_BYTES:0u;}
uint32_t bf_crc32(uint32_t running,const uint8_t *p,size_t n){size_t i;uint32_t c=~running;unsigned j;
 for(i=0;i<n;i++){c^=p[i];for(j=0;j<8;j++)c=(c>>1)^((0u-(c&1u))&0xedb88320u);}return ~c;}
static int in_region(uint32_t a,uint32_t n){return a>=BF_BASE&&a<=BF_END&&n<=BF_END-a;}
static int rd(const bf_store*s,uint32_t a,uint8_t*d,uint32_t n){return in_region(a,n)&&s&&s->read&&!s->read(s->context,a,d,n)?BF_OK:BF_ERROR;}
static int wr(const bf_store*s,uint32_t a,const uint8_t*d,uint32_t n){return in_region(a,n)&&s&&s->write_enabled&&s->program&&n<=256u&&n&&((a&255u)+n)<=256u&&!s->program(s->context,a,d,n)?BF_OK:BF_ERROR;}
static int er(const bf_store*s,uint32_t a){return in_region(a,BF_SECTOR)&&s&&s->write_enabled&&s->erase4k&&!(a&(BF_SECTOR-1u))&&!s->erase4k(s->context,a)?BF_OK:BF_ERROR;}
/* 28-byte header: magic, version, slot, rate, length, audio CRC, header CRC */
static void header(uint8_t*h,uint8_t slot,uint32_t checksum){size_t i;for(i=0;i<28u;i++)h[i]=0xffu;
 h[0]='B';h[1]='B';h[2]='F';h[3]='1';put32(h+4,BF_FILE_VERSION);put32(h+8,slot);
 put32(h+12,BF_RATE);put32(h+16,BF_AUDIO_BYTES);put32(h+20,checksum);
 put32(h+24,bf_crc32(0,h+4,20));}
static int audio_crc(const bf_store*s,uint8_t slot,uint32_t*out){uint32_t i,c=0u,b=bf_address(slot);uint8_t p[256];
 for(i=0;i<BF_AUDIO_BYTES;i+=256u){if(rd(s,b+BF_HDR_BYTES+i,p,sizeof p))return BF_ERROR;c=bf_crc32(c,p,sizeof p);}
 *out=c;return BF_OK;}
int bf_slot_valid(const bf_store*s,uint8_t slot,uint32_t*checksum){uint8_t h[28];uint32_t crc=0u;
 if(!bf_address(slot))return BF_BAD_SLOT;
 if(rd(s,bf_address(slot),h,sizeof h))return BF_ERROR;
 if(h[0]!='B'||h[1]!='B'||h[2]!='F'||h[3]!='1'||get32(h+4)!=BF_FILE_VERSION||
    get32(h+8)!=slot||get32(h+12)!=BF_RATE||get32(h+16)!=BF_AUDIO_BYTES||
    get32(h+24)!=bf_crc32(0,h+4,20))return 0;
 if(audio_crc(s,slot,&crc))return BF_ERROR;
 if(checksum)*checksum=crc;
 return crc==get32(h+20)?1:0;
}
void bf_cancel(bf_transaction*t){if(t){t->active=0;t->verified=0;t->buffered=0;}}
int bf_start(bf_transaction*t,const bf_store*s,uint8_t slot,uint16_t nonce,
 uint32_t expected_crc,int song_blank,int idle,int mac_backup_verified,
 int replace_anyway,int user_confirmed){uint32_t i,base=bf_address(slot);
 if(!t||!s||!s->read||!s->program||!s->erase4k||!s->invalidate_playback||!base||nonce>=16384u)return BF_ERROR;
 if(t->active)return BF_BUSY;
 if(!s->write_enabled||!song_blank||!idle||!user_confirmed||(!mac_backup_verified&&!replace_anyway))return BF_LOCKED;
 /* Prevent playback of an about-to-be-erased sound BEFORE first erase. */
 s->invalidate_playback(s->context,slot);
 /* Erase sectors ON DEMAND, avoiding a long blocking BEGIN and allowing WDT feeds.
  * A slot has no redundant copy. Interrupted upload leaves it unusable. */
 *t=(bf_transaction){0};t->store=*s;t->slot=slot;t->nonce=nonce;
 t->expected_crc=expected_crc;t->active=1u;
 /* Erase the first sector including old committed header up front. */
 if(er(s,base)){bf_cancel(t);return BF_ERROR;}
 /* No write to project sectors, factory firmware, or adjacent slots. */
 for(i=0u;i<sizeof(t->page);i++)t->page[i]=0xffu;
 return BF_OK;
}
int bf_chunk(bf_transaction*t,uint16_t nonce,uint16_t index,const uint8_t bytes[32]){
 uint32_t off,base;uint16_t j;
 if(!t||!t->active||t->verified||t->nonce!=nonce||!bytes||
    t->next_chunk>=BF_AUDIO_BYTES/32u||index!=t->next_chunk)return BF_ORDER;
 for(j=0u;j<32u;j++){t->page[t->buffered+j]=bytes[j];}
 t->buffered+=32u;
 if(t->buffered==256u){
  base=bf_address(t->slot);
  off=base+BF_HDR_BYTES+(uint32_t)(t->next_chunk+1u)*32u-256u;
  if((off&(BF_SECTOR-1u))==0u && er(&t->store,off))return BF_ERROR;
  if(wr(&t->store,off,t->page,256u))return BF_ERROR;
  t->buffered=0u;
 }
 t->rolling_crc=bf_crc32(t->rolling_crc,bytes,32u);t->next_chunk++;return BF_OK;
}
int bf_verify(bf_transaction*t,uint16_t nonce){uint32_t found=0u;
 if(!t||!t->active||t->nonce!=nonce||t->buffered||t->next_chunk!=BF_AUDIO_BYTES/32u)return BF_ORDER;
 if(t->rolling_crc!=t->expected_crc)return BF_CRC;
 if(audio_crc(&t->store,t->slot,&found))return BF_ERROR;
 if(found!=t->expected_crc)return BF_CRC;
 t->verified=1u;return BF_OK;
}
int bf_commit(bf_transaction*t,uint16_t nonce){uint8_t h[28];uint32_t found=0u,base;
 if(!t||!t->active||!t->verified||t->nonce!=nonce)return BF_ORDER;
 base=bf_address(t->slot);header(h,t->slot,t->expected_crc);
 /* Commit header LAST: power failure cannot leave a partially received valid slot. */
 if(wr(&t->store,base+4u,h+4u,24u)||wr(&t->store,base,h,4u))return BF_ERROR;
 if(bf_slot_valid(&t->store,t->slot,&found)!=1||found!=t->expected_crc)return BF_CRC;
 bf_cancel(t);return BF_OK;
}
int bf_readback_begin(bf_read_session*session,const bf_store*s,uint8_t slot){
 uint32_t crc=0u;
 if(!session||!s||!s->read)return BF_ERROR;
 if(bf_slot_valid(s,slot,&crc)!=1)return BF_NOT_READY;
 *session=(bf_read_session){0};session->store=*s;session->slot=slot;
 session->expected_crc=crc;session->active=1u;return BF_OK;
}
int bf_readback_chunk(bf_read_session*session,uint16_t index,uint8_t out[32]){
 if(!session||!session->active||!out||session->next_chunk!=index||
    index>=BF_AUDIO_BYTES/32u)return BF_ORDER;
 if(rd(&session->store,bf_address(session->slot)+BF_HDR_BYTES+(uint32_t)index*32u,out,32u)){
  session->active=0u;return BF_ERROR;
 }
 session->rolling_crc=bf_crc32(session->rolling_crc,out,32u);
 session->next_chunk++;return BF_OK;
}
int bf_readback_finish(bf_read_session*session){
 if(!session||!session->active||session->next_chunk!=BF_AUDIO_BYTES/32u)return BF_ORDER;
 session->active=0u;
 return session->rolling_crc==session->expected_crc?BF_OK:BF_CRC;
}
