/* A/B/C single active version. No double-buffer, no old ROM bank.
 * This module performs NOR calls ONLY through the caller's guarded adapter;
 * Stage AU FM798 does NOT link it to hardware. See header for requirements.
 */
#include "bbau_onecopy_tx.h"
#include <stddef.h>
uint32_t bbau_crc32(uint32_t crc,const uint8_t *p,uint32_t n){
 uint32_t i,j;crc=~crc;
 for(i=0u;i<n;i++){
  crc^=p[i];
  for(j=0u;j<8u;j++)crc=(crc>>1u)^((0u-(crc&1u))&0xEDB88320u);
 }
 return ~crc;
}
static uint32_t get32(const uint8_t *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void set32(uint8_t *p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
uint32_t bbau_base(uint8_t s){return s==0u?0x80000u:s==1u?0x5a000u:s==2u?0x6d000u:0u;}
static int bounds(uint32_t base,uint32_t off,uint32_t n){
 return base>=0x5a000u&&base<0x93000u&&off>=base&&n&&n<=0x13000u&&off-base<=0x13000u-n;
}
static int rd(const bbau_io *io,uint32_t base,uint32_t at,uint8_t*d,uint32_t n){
 if(!io||!io->read||!d||!bounds(base,at,n))return BBAU_BAD;
 return io->read(io->ctx,at,d,n)?BBAU_IO:BBAU_OK;
}
static int wr(const bbau_io *io,uint32_t base,uint32_t at,const uint8_t*d,uint32_t n){
 if(!io||!io->owned_by_bboy||!io->write_authorised||!io->program||!d||!n||n>256u||
    !bounds(base,at,n)||((at&255u)+n)>256u)return BBAU_LOCKED;
 return io->program(io->ctx,at,d,n)?BBAU_IO:BBAU_OK;
}
int bbau_validate(const bbau_io *io,uint8_t slot){
 uint8_t h[20],p[256];uint32_t base=bbau_base(slot),i,crc=0;
 if(!base||!io||!io->owned_by_bboy)return BBAU_LOCKED;
 if(rd(io,base,base,h,sizeof(h)))return BBAU_IO;
 if(get32(h)!=BBA_MAGIC||get32(h+4)!=BBA_VERSION||get32(h+8)!=BBA_AUDIO||
    get32(h+16)!=BBA_SAMPLE_RATE)return BBAU_BAD;
 for(i=0;i<BBA_AUDIO;i+=sizeof(p)){
  if(rd(io,base,base+BBA_HEADER+i,p,sizeof(p)))return BBAU_IO;
  crc=bbau_crc32(crc,p,sizeof(p));
 }
 return crc==get32(h+12)?BBAU_OK:BBAU_CRC;
}
void bbau_abort(bbau_upload *tx){if(tx){tx->active=0u;tx->buffered=0u;}}
int bbau_begin(bbau_upload *tx,const bbau_io *io,uint8_t slot,uint32_t len,uint32_t crc,
 int transport_idle,int project_blank,int backup_attested,int explicit_replace_anyway){
 uint32_t s,base=bbau_base(slot);
 if(!tx)return BBAU_BAD;
 bbau_abort(tx);
 if(!base||!io||!io->read||!io->erase4k||!io->program||
    !io->invalidate_playback||!io->validate_playback)return BBAU_BAD;
 if(!io->owned_by_bboy||!io->write_authorised||!transport_idle||!project_blank||
    (!backup_attested&&!explicit_replace_anyway))return BBAU_LOCKED;
 if(len!=BBA_AUDIO)return BBAU_BAD;
 /* Invalidate before FIRST destructive operation, including failing erase. */
 io->invalidate_playback(io->ctx,slot);
 for(s=base;s<base+0x13000u;s+=BBA_SECTOR)
  if(io->erase4k(io->ctx,s))return BBAU_IO;
 tx->io=io;tx->slot=slot;tx->base=base;tx->expected_crc=crc;
 tx->actual_crc=0u;tx->offset=0u;tx->buffered=0u;tx->active=1u;
 return BBAU_OK;
}
int bbau_write(bbau_upload *tx,const uint8_t *chunk,uint32_t n){
 uint32_t i;int rc;
 if(!tx||!tx->active||!chunk||!n||n>32u||n>BBA_AUDIO-tx->offset)return BBAU_ORDER;
 for(i=0;i<n;i++){
  tx->cache[tx->buffered++]=chunk[i];
  if(tx->buffered==BBA_PAGE){
   rc=wr(tx->io,tx->base,tx->base+BBA_HEADER+tx->offset+i+1u-BBA_PAGE,tx->cache,BBA_PAGE);
   if(rc){bbau_abort(tx);return rc;}
   tx->buffered=0u;
  }
 }
 tx->actual_crc=bbau_crc32(tx->actual_crc,chunk,n);
 tx->offset+=n;
 return BBAU_OK;
}
int bbau_commit(bbau_upload *tx){
 uint8_t h[20],p[256];uint32_t i,crc=0;int rc;
 if(!tx||!tx->active||tx->offset!=BBA_AUDIO||tx->buffered)return BBAU_ORDER;
 if(tx->expected_crc!=tx->actual_crc){bbau_abort(tx);return BBAU_CRC;}
 for(i=0;i<BBA_AUDIO;i+=sizeof(p)){
  rc=rd(tx->io,tx->base,tx->base+BBA_HEADER+i,p,sizeof(p));
  if(rc){bbau_abort(tx);return rc;}
  crc=bbau_crc32(crc,p,sizeof(p));
 }
 if(crc!=tx->expected_crc){bbau_abort(tx);return BBAU_CRC;}
 for(i=0;i<sizeof(h);i++)h[i]=0xffu;
 set32(h+4,BBA_VERSION);set32(h+8,BBA_AUDIO);
 set32(h+12,tx->expected_crc);set32(h+16,BBA_SAMPLE_RATE);
 rc=wr(tx->io,tx->base,tx->base+4u,h+4u,16u);
 if(!rc){set32(h,BBA_MAGIC);rc=wr(tx->io,tx->base,tx->base,h,4u);}
 if(rc){bbau_abort(tx);return rc;}
 rc=bbau_validate(tx->io,tx->slot);
 if(!rc)tx->io->validate_playback(tx->io->ctx,tx->slot);
 bbau_abort(tx);
 return rc;
}
