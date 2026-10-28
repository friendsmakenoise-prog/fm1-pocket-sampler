/* Single-copy A transaction. NEVER link to stock flash area without a
 * new linker/JLFS manifest that excludes BBA_SLOT_A..BBA_SLOT_END. */
#include "bba_slot.h"
#include <stddef.h>
static void put32(uint8_t *p,uint32_t n){p[0]=(uint8_t)n;p[1]=(uint8_t)(n>>8);p[2]=(uint8_t)(n>>16);p[3]=(uint8_t)(n>>24);}
static uint32_t get32(const uint8_t*p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
uint32_t bba_crc32(uint32_t crc,const uint8_t *p,uint32_t n){
 uint32_t i,j;crc=~crc;
 for(i=0;i<n;i++){crc^=p[i];for(j=0;j<8;j++)crc=(crc>>1)^((0u-(crc&1u))&0xEDB88320u);}
 return ~crc;
}
static int valid_io(const bba_flash *io){return io&&io->read&&io->erase4k&&io->program;}
static int wr(const bba_flash*io,uint32_t off,const uint8_t*d,uint32_t n){
 if(!valid_io(io)||!io->owned_by_bboy||!io->write_authorised||!d||!n||n>256u||
    off<BBA_SLOT_A||off>=BBA_SLOT_END||n>BBA_SLOT_END-off||((off&255u)+n)>256u)return BBA_LOCKED;
 return io->program(io->ctx,off,d,n)?BBA_IOERR:BBA_OK;
}
static int rd(const bba_flash *io,uint32_t off,uint8_t*d,uint32_t n){
 if(!io||!io->read||!d||!n||off<BBA_SLOT_A||off>=BBA_SLOT_END||n>BBA_SLOT_END-off)return BBA_INVALID;
 return io->read(io->ctx,off,d,n)?BBA_IOERR:BBA_OK;
}
/* 'BMA1' is programmed last. An interrupted erase/program never makes a
 * valid file visible. This doesn't preserve the overwritten old sample. */
int bba_validate(const bba_flash *io,uint32_t *length,uint32_t *crc){
 uint8_t head[20],buffer[256];uint32_t off,actual=0u,n,expected;
 if(!io||!io->owned_by_bboy)return BBA_LOCKED;
 if(rd(io,BBA_SLOT_A,head,sizeof(head)))return BBA_IOERR;
 if(get32(head)!=BBA_MAGIC||get32(head+4)!=BBA_VERSION||
    get32(head+8)!=BBA_AUDIO||get32(head+16)!=BBA_SAMPLE_RATE)return BBA_INVALID;
 expected=get32(head+12);
 for(off=0u;off<BBA_AUDIO;off+=n){
  n=BBA_AUDIO-off;if(n>sizeof(buffer))n=sizeof(buffer);
  if(rd(io,BBA_SLOT_A+BBA_HEADER+off,buffer,n))return BBA_IOERR;
  actual=bba_crc32(actual,buffer,n);
 }
 if(actual!=expected)return BBA_CRCFAIL;
 if(length)*length=BBA_AUDIO;
 if(crc)*crc=actual;
 return BBA_OK;
}
void bba_abort(bba_upload *u){if(u){u->active=0;u->verified=0;u->buffered=0;}}
int bba_begin(bba_upload *u,const bba_flash *io,uint32_t length,uint32_t crc,
              int transport_stopped,int blank_project,int companion_backup_verified){
 uint32_t s;
 if(!u||!valid_io(io))return BBA_INVALID;
 bba_abort(u);
 if(!io->owned_by_bboy||!io->write_authorised)return BBA_LOCKED;
 if(!transport_stopped||!blank_project||!companion_backup_verified)return BBA_LOCKED;
 if(length!=BBA_AUDIO)return BBA_INVALID;
 /* Erase exactly 19 sectors; never touch OEM VM >=0x93000. */
 for(s=BBA_SLOT_A;s<BBA_SLOT_END;s+=BBA_SECTOR)
  if(io->erase4k(io->ctx,s))return BBA_IOERR;
 u->flash=io;u->expected_crc=crc;u->actual_crc=0u;u->offset=0u;
 u->buffered=0u;u->verified=0u;u->active=1u;
 return BBA_OK;
}
int bba_chunk(bba_upload *u,const uint8_t *data,uint32_t len){
 uint32_t i;int rc;
 if(!u||!u->active||!data||!len||len>32u||len>BBA_AUDIO-u->offset)return BBA_ORDER;
 for(i=0;i<len;i++){
  u->cache[u->buffered++]=data[i];
  if(u->buffered==BBA_PAGE){
   rc=wr(u->flash,BBA_SLOT_A+BBA_HEADER+u->offset+i+1u-BBA_PAGE,u->cache,BBA_PAGE);
   if(rc){bba_abort(u);return rc;}
   u->buffered=0u;
  }
 }
 u->actual_crc=bba_crc32(u->actual_crc,data,len);
 u->offset+=len;
 return BBA_OK;
}
int bba_finish(bba_upload *u){
 uint8_t h[20],check[256];uint32_t i,n,crc=0u;int rc;
 if(!u||!u->active||u->offset!=BBA_AUDIO||u->buffered)return BBA_ORDER;
 if(u->actual_crc!=u->expected_crc){bba_abort(u);return BBA_CRCFAIL;}
 /* Read back ALL 300 programmed 256B pages before making audio visible. */
 for(i=0;i<BBA_AUDIO;i+=n){
  n=BBA_AUDIO-i;if(n>sizeof(check))n=sizeof(check);
  if(rd(u->flash,BBA_SLOT_A+BBA_HEADER+i,check,n)){bba_abort(u);return BBA_IOERR;}
  crc=bba_crc32(crc,check,n);
 }
 if(crc!=u->expected_crc){bba_abort(u);return BBA_CRCFAIL;}
 for(i=0;i<sizeof(h);i++)h[i]=0xffu;
 put32(h+4,BBA_VERSION);put32(h+8,BBA_AUDIO);
 put32(h+12,u->expected_crc);put32(h+16,BBA_SAMPLE_RATE);
 /* First program metadata, then the MAGIC as independent final commit. */
 rc=wr(u->flash,BBA_SLOT_A+4u,h+4u,16u);
 if(!rc){put32(h,BBA_MAGIC);rc=wr(u->flash,BBA_SLOT_A,h,4u);}
 bba_abort(u);
 if(rc)return rc;
 return bba_validate(u->flash,0,0);
}
