/* AC79 VM logical-ID journal. Freestanding C11. Neither this source nor the
 * integration package enables writes to the FM-1. Callbacks are NULL by default.
 * Each copy has 8 independent records; matching generation/length/CRC/bank
 * on all eight is the commit condition. A torn write can invalidate ONLY the
 * target copy; previous copy is never addressed by save().
 */
#include "bbvm_store.h"
#define BBVM_TAG 0x514d5642u /* BVMQ */
#define BBVM_MISSING -404 /* callback contract: absent VM id */
static uint32_t rd32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void wr32(uint8_t*p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
static uint16_t rd16(const uint8_t*p){return (uint16_t)((uint16_t)p[0]|((uint16_t)p[1]<<8));}
static void wr16(uint8_t*p,uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static uint32_t crc_add(uint32_t c,const uint8_t*p,size_t n){size_t i;unsigned j;for(i=0;i<n;i++){c^=p[i];for(j=0;j<8;j++)c=(c>>1)^(0xedb88320u & (0u-(c&1u)));}return c;}
static uint32_t crc(const uint8_t*p,size_t n){return ~crc_add(~0u,p,n);}
static int eq(const uint8_t*a,const uint8_t*b,size_t n){size_t i;for(i=0;i<n;i++)if(a[i]!=b[i])return 0;return 1;}
static void cp(uint8_t*d,const uint8_t*s,size_t n){size_t i;for(i=0;i<n;i++)d[i]=s[i];}
static void zeros(uint8_t*p,size_t n){size_t i;for(i=0;i<n;i++)p[i]=0u;}
static int ready(const bbvm_io*io,int w){size_t s,k,j;
 if(!io||io->approved!=BBVM_READY_TOKEN||!io->read||(w&&!io->write))return 0;
 for(s=0;s<2u;s++)for(k=0;k<BBVM_PARTS;k++){
  uint16_t id=io->ids[s][k];if(id<1u||id>BBVM_MAX_ID)return 0;
  for(j=0;j<k+BBVM_PARTS*s;j++){
   uint16_t prev=io->ids[j/BBVM_PARTS][j%BBVM_PARTS];if(prev==id)return 0;
  }
 }
 return 1;
}
/* Header fields: 0 magic, 4 generation, 8 total BBP length, 10 piece length,
 * 12 full-record CRC32, 16 piece CRC32, 20 32-byte *actual* bank SHA256,
 * 52 slot, 53 part, 54 header CRC32 (bytes 0..53), 58..63 reserved zero.
 */
static int make_header(uint8_t*h,uint32_t gen,uint16_t n,uint16_t count,
                  uint32_t total_crc,uint32_t piece_crc,const uint8_t actual[32],int slot,int part){
 zeros(h,BBVM_HEAD);wr32(h,BBVM_TAG);wr32(h+4,gen);wr16(h+8,n);wr16(h+10,count);
 wr32(h+12,total_crc);wr32(h+16,piece_crc);cp(h+20,actual,32u);
 h[52]=(uint8_t)slot;h[53]=(uint8_t)part;wr32(h+54,crc(h,54u));return 0;
}
static int check_header(const uint8_t*h,const uint8_t actual[32],int slot,int part){
 size_t i;if(rd32(h)!=BBVM_TAG||!eq(h+20,actual,32u)||h[52]!=(uint8_t)slot||
 h[53]!=(uint8_t)part||rd32(h+54)!=crc(h,54u)||rd16(h+8)<56u||
 rd16(h+8)>BBVM_MAX||rd16(h+10)>BBVM_PIECE)return 0;
 for(i=58u;i<BBVM_HEAD;i++)if(h[i]!=0u)return 0;
 return 1;
}
typedef struct {int state;uint32_t generation;uint16_t length;uint32_t sum;} probe;
/* state=0 all missing; state=1 fully authenticated; state=2 incomplete owned;
 * state=3 foreign occupied; state=4 I/O failure. Cannot claim foreign keys. */
static void probe_copy(const bbvm_io*io,int slot,const uint8_t actual[32],probe*p){
 uint8_t buf[BBVM_ITEM];uint8_t first[BBVM_HEAD];uint32_t c=~0u;int have=0,absent=0;
 size_t k,expected;uint16_t n=0;
 p->state=0;p->generation=0u;p->length=0u;p->sum=0u;
 for(k=0;k<BBVM_PARTS;k++){
  int got=io->read(io->ctx,io->ids[slot][k],buf,BBVM_ITEM);
  if(got==BBVM_MISSING){absent++;continue;}
  if(got<0){p->state=4;return;}
  if(got<(int)BBVM_HEAD){p->state=3;return;}
  if(!check_header(buf,actual,slot,(int)k)){p->state=3;return;}
  if(!have){cp(first,buf,BBVM_HEAD);n=rd16(first+8);}
  else if(rd32(buf+4)!=rd32(first+4)||rd16(buf+8)!=n||
          rd32(buf+12)!=rd32(first+12)){p->state=2;return;}
  expected=k*BBVM_PIECE<n?(size_t)n-k*BBVM_PIECE:0u;
  if(expected>BBVM_PIECE)expected=BBVM_PIECE;
  if(rd16(buf+10)!=expected||got!=(int)(BBVM_HEAD+expected)||
     rd32(buf+16)!=crc(buf+BBVM_HEAD,expected)){p->state=2;return;}
  c=crc_add(c,buf+BBVM_HEAD,expected);have++;
 }
 if(!have && absent==(int)BBVM_PARTS)return;
 if(absent || have!=(int)BBVM_PARTS){p->state=2;return;}
 if((~c)!=rd32(first+12)){p->state=2;return;}
 p->state=1;p->generation=rd32(first+4);p->length=n;p->sum=rd32(first+12);
}
static int freshest(const probe*a,const probe*b){
 if(a->state!=1&&b->state!=1)return -1;
 if(a->state!=1)return 1;
 if(b->state!=1)return 0;
 {uint32_t d=b->generation-a->generation;return d&&d<0x80000000u?1:0;}
}
static int load_one(const bbvm_io*io,int slot,const probe*p,uint8_t*out,size_t cap,
                    const uint8_t actual[32],const uint8_t legacy[32],bbvm_validate_fn valid,void*ctx){
 uint8_t buf[BBVM_ITEM];size_t k,sz;uint32_t c=~0u;
 if(cap<p->length)return BBVM_FULL;
 for(k=0;k<BBVM_PARTS;k++){
  int got=io->read(io->ctx,io->ids[slot][k],buf,BBVM_ITEM);
  sz=k*BBVM_PIECE<p->length?(size_t)p->length-k*BBVM_PIECE:0u;
  if(sz>BBVM_PIECE)sz=BBVM_PIECE;
  if(got!=(int)(BBVM_HEAD+sz)||!check_header(buf,actual,slot,(int)k)||
     rd32(buf+4)!=p->generation||rd16(buf+8)!=p->length||rd32(buf+12)!=p->sum||
     rd16(buf+10)!=sz||rd32(buf+16)!=crc(buf+BBVM_HEAD,sz))return BBVM_VERIFY;
  cp(out+k*BBVM_PIECE,buf+BBVM_HEAD,sz);c=crc_add(c,buf+BBVM_HEAD,sz);
 }
 if((~c)!=p->sum||rd32(out+12)!=p->generation||!valid(out,p->length,legacy,ctx))return BBVM_VERIFY;
 return BBVM_OK;
}
int bbvm_load(const bbvm_io*io,uint8_t*out,size_t cap,size_t*written,
              const uint8_t actual[32],const uint8_t legacy[32],bbvm_validate_fn valid,void*ctx){
 probe p[2];int n,rc;
 if(written)*written=0u;
 if(!ready(io,0)||!out||!written||!actual||!legacy||!valid)return BBVM_UNBOUND;
 probe_copy(io,0,actual,&p[0]);probe_copy(io,1,actual,&p[1]);
 if(p[0].state==4||p[1].state==4)return BBVM_IO;
 if(p[0].state==3||p[1].state==3)return BBVM_CLAIM;
 n=freshest(&p[0],&p[1]);if(n<0)return BBVM_EMPTY;
 rc=load_one(io,n,&p[n],out,cap,actual,legacy,valid,ctx);
 if(rc==BBVM_OK){*written=p[n].length;return rc;}
 if(rc==BBVM_FULL)return rc;
 if(p[1-n].state==1){rc=load_one(io,1-n,&p[1-n],out,cap,actual,legacy,valid,ctx);
  if(rc==BBVM_OK){*written=p[1-n].length;return rc;}}
 return BBVM_VERIFY;
}
int bbvm_save(const bbvm_io*io,const uint8_t*bbp,size_t n,
              const uint8_t actual[32],const uint8_t legacy[32],bbvm_validate_fn valid,void*ctx){
 probe p[2];int latest,target;size_t k,sz;uint32_t gen,sum;uint8_t buf[BBVM_ITEM];
 if(!ready(io,1)||!bbp||!actual||!legacy||!valid)return BBVM_UNBOUND;
 if(n<56u||n>BBVM_MAX)return BBVM_BAD;
 gen=rd32(bbp+12);
 if(!valid(bbp,n,legacy,ctx))return BBVM_BAD;
 probe_copy(io,0,actual,&p[0]);probe_copy(io,1,actual,&p[1]);
 if(p[0].state==4||p[1].state==4)return BBVM_IO;
 if(p[0].state==3||p[1].state==3)return BBVM_CLAIM;
 latest=freshest(&p[0],&p[1]);
 if(latest>=0){uint32_t d=gen-p[latest].generation;if(d==0u||d>=0x80000000u)return BBVM_BAD;}
 target=latest<0?0:1-latest;
 sum=crc(bbp,n);
 for(k=0;k<BBVM_PARTS;k++){
  sz=k*BBVM_PIECE<n?n-k*BBVM_PIECE:0u;if(sz>BBVM_PIECE)sz=BBVM_PIECE;
  make_header(buf,gen,(uint16_t)n,(uint16_t)sz,sum,crc(bbp+(sz?k*BBVM_PIECE:0u),sz),actual,target,(int)k);
  cp(buf+BBVM_HEAD,bbp+(sz?k*BBVM_PIECE:0u),sz);
  if(io->write(io->ctx,io->ids[target][k],buf,(uint16_t)(BBVM_HEAD+sz))!=(int)(BBVM_HEAD+sz))return BBVM_IO;
 }
 probe_copy(io,target,actual,&p[target]);
 return p[target].state==1&&p[target].generation==gen&&p[target].length==n?BBVM_OK:BBVM_VERIFY;
}
