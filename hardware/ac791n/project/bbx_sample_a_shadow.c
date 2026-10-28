/* BBX1 Sample A shadow copy / atomic header-last commit. GPL-3.0-compatible.
 * Stage AE strict ownership check. Host prototype only. No hardware flash calls or USB access.
 * The HAL MUST restrict read/erase/program to BBX_A_LO..BBX_A_HI.
 */
#include "bbx_sample_a_shadow.h"
#if !defined(BBX_STAGEAB_HOST_TEST) || BBX_STAGEAB_HOST_TEST != 1
#error "STOP: Stage AB is an offline host-only shadow-store prototype"
#endif
#include <string.h>

static uint32_t rd32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void wr32(uint8_t*p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
static int inside(uint32_t at,uint32_t n){return at>=BBX_A_LO&&at<=BBX_A_HI&&n<=BBX_A_HI-at;}
static uint32_t base_for(unsigned i){return BBX_A_LO+(uint32_t)i*BBX_A_SLOT_BYTES;}
uint32_t bbx_a_crc32(uint32_t crc,const uint8_t*data,uint32_t n){
  uint32_t i,j;crc=~crc;
  for(i=0;i<n;i++){crc^=data[i];for(j=0;j<8;j++)crc=(crc>>1)^((0u-(crc&1u))&0xEDB88320u);}
  return ~crc;
}
static int valid_read(const bbx_a_io*io){return io&&io->read;}
static int valid_io(const bbx_a_io*io){return valid_read(io)&&io->erase&&io->program;}
static int payload_ok(const bbx_a_io*io,uint32_t base,uint32_t crc){
  uint8_t buf[256];uint32_t pos=0,c=0,n;
  while(pos<BBX_A_SAMPLE_BYTES){n=BBX_A_SAMPLE_BYTES-pos;if(n>sizeof buf)n=sizeof buf;
    if(io->read(io->ctx,base+BBX_A_PAYLOAD_OFF+pos,buf,n))return 0;
    c=bbx_a_crc32(c,buf,n);pos+=n;
  }
  return c==crc;
}
static int slot_ok(const bbx_a_io*io,uint32_t base,bbx_a_saved*out){
  uint8_t h[BBX_A_HDR_LEN];uint32_t check;
  if(!inside(base,BBX_A_SLOT_BYTES)||io->read(io->ctx,base,h,sizeof h))return 0;
  if(rd32(h)!=BBX_A_MAGIC||rd32(h+4)!=1u||rd32(h+12)!=BBX_A_SAMPLE_BYTES||rd32(h+16)!=14400u||rd32(h+20)!=1u)return 0;
  check=bbx_a_crc32(0,h,28);
  if(check!=rd32(h+28)||!payload_ok(io,base,rd32(h+24)))return 0;
  out->base=base;out->seq=rd32(h+8);out->crc=rd32(h+24);return 1;
}
int bbx_a_scan(const bbx_a_io*io,bbx_a_saved*out){
  bbx_a_saved a,b;int av,bv;
  if(!valid_read(io)||!out)return BBX_A_INPUT;
  av=slot_ok(io,base_for(0),&a);bv=slot_ok(io,base_for(1),&b);
  if(!av&&!bv)return BBX_A_NONE;
  /* wrap-safe sequence ordering; unlikely 2^31 ambiguity is handled fail-closed */
  if(av&&bv){
    if(a.seq==b.seq||(uint32_t)(a.seq-b.seq)==0x80000000u)return BBX_A_CORRUPT;
    *out=((int32_t)(a.seq-b.seq)>0)?a:b;
  }else *out=av?a:b;
  return BBX_A_OK;
}
/* A blank header is NOT proof of an unused 19-sector slot.
 * All bytes must be FF or an already authenticated BBX record. A torn upload
 * without an authenticated header is deliberately quarantined, NOT erased.
 * This stops raw NOR overwrites of foreign OEM/third-party VM data.
 */
static int entirely_blank(const bbx_a_io*io,uint32_t base){
  uint8_t buf[256];uint32_t pos,i;
  for(pos=0;pos<BBX_A_SLOT_BYTES;pos+=(uint32_t)sizeof buf){
    if(io->read(io->ctx,base+pos,buf,(uint32_t)sizeof buf))return -1;
    for(i=0;i<sizeof buf;i++)if(buf[i]!=255u)return 0;
  }
  return 1;
}
int bbx_a_read_byte(const bbx_a_io*io,const bbx_a_saved*active,uint32_t frame,uint8_t*code){
  uint32_t base;
  if(!valid_read(io)||!active||!code||frame>=BBX_A_SAMPLE_BYTES)return BBX_A_INPUT;
  base=active->base;
  if((base!=base_for(0)&&base!=base_for(1))||!inside(base,BBX_A_SLOT_BYTES))return BBX_A_INPUT;
  if(!inside(base+BBX_A_PAYLOAD_OFF+frame,1u))return BBX_A_INPUT;
  return io->read(io->ctx,base+BBX_A_PAYLOAD_OFF+frame,code,1u)?BBX_A_IO:BBX_A_OK;
}
int bbx_a_begin(bbx_a_txn*t,const bbx_a_io*io,uint32_t expected_crc){
  bbx_a_saved cur;uint32_t i;int rc;
  if(!t||!valid_io(io))return BBX_A_INPUT;
  memset(t,0,sizeof *t);t->io=*io;
  rc=bbx_a_scan(io,&cur);
  if(rc!=BBX_A_OK&&rc!=BBX_A_NONE)return rc;
  t->base=(rc==BBX_A_NONE||cur.base==base_for(1))?base_for(0):base_for(1);
  t->seq=(rc==BBX_A_NONE)?1u:cur.seq+1u;
  t->expected_crc=expected_crc;
  if(!inside(t->base,BBX_A_SLOT_BYTES))return BBX_A_INPUT;
  /* Check the ENTIRE inactive slot BEFORE its FIRST erase. */
  {
    bbx_a_saved prior;int state;
    state=slot_ok(io,t->base,&prior);
    if(!state){
      state=entirely_blank(io,t->base);
      if(state<0)return BBX_A_IO;
      if(state==0)return BBX_A_FOREIGN;
    }
  }
  for(i=0;i<BBX_A_SLOT_BYTES;i+=BBX_A_SECTOR){
    if(io->erase(io->ctx,t->base+i)){t->failed=1u;return BBX_A_IO;}
  }
  t->started=1u;return BBX_A_OK;
}
int bbx_a_feed(bbx_a_txn*t,uint32_t offset,const uint8_t*bytes,uint32_t n){
  uint32_t at;
  if(!t||!t->started||t->failed||!bytes||n==0u||n>BBX_A_CHUNK)return BBX_A_INPUT;
  if(offset!=t->offset||n>BBX_A_SAMPLE_BYTES-offset){t->failed=1u;return BBX_A_ORDER;}
  at=t->base+BBX_A_PAYLOAD_OFF+offset;
  if(!inside(at,n)||((at&255u)+n)>256u||t->io.program(t->io.ctx,at,bytes,n)){
    t->failed=1u;return BBX_A_IO;
  }
  t->running_crc=bbx_a_crc32(t->running_crc,bytes,n);
  t->offset+=n;return BBX_A_OK;
}
int bbx_a_finish(bbx_a_txn*t){
  uint8_t h[BBX_A_HDR_LEN],verify[BBX_A_HDR_LEN];bbx_a_saved selected;
  if(!t||!t->started||t->failed)return BBX_A_ABORTED;
  if(t->offset!=BBX_A_SAMPLE_BYTES||t->running_crc!=t->expected_crc){t->failed=1u;return BBX_A_CORRUPT;}
  if(!payload_ok(&t->io,t->base,t->expected_crc)){t->failed=1u;return BBX_A_CORRUPT;}
  memset(h,0xff,sizeof h);
  wr32(h,BBX_A_MAGIC);wr32(h+4,1u);wr32(h+8,t->seq);
  wr32(h+12,BBX_A_SAMPLE_BYTES);wr32(h+16,14400u);wr32(h+20,1u);
  wr32(h+24,t->expected_crc);wr32(h+28,bbx_a_crc32(0,h,28));
  if(t->io.program(t->io.ctx,t->base,h,sizeof h)||
     t->io.read(t->io.ctx,t->base,verify,sizeof verify)||memcmp(h,verify,sizeof h)){
    t->failed=1u;return BBX_A_IO;
  }
  /* The new record must now be independently loadable and selected. */
  if(bbx_a_scan(&t->io,&selected)!=BBX_A_OK||selected.base!=t->base||selected.seq!=t->seq){
    t->failed=1u;return BBX_A_CORRUPT;
  }
  t->started=0u;return BBX_A_OK;
}
void bbx_a_abort(bbx_a_txn*t){if(t){t->failed=1u;t->started=0u;}}
