/* Stage N FM-1_785 development: compact, two-sector-per-copy NOR journal.
 * Source-only hardware-neutral component. NO embedded NOR driver included.
 * Do not bind to manufacturer VM, stock-settings gap, or OTA write API absent
 * evidence of physical ownership, update retention, and safe recovery.
 */
#include "bbn_journal.h"
/* AC791N JieLi uses a freestanding runtime: string.h is not available.
 * Keep the journal self-contained and preserve equality-only comparisons.
 * Volatile byte accesses also prevent host optimisers from synthesising
 * unresolved memcpy/memset runtime calls in the embedded target. */
static void bbn_bytes_fill(void *dst,uint8_t value,size_t length){
 volatile uint8_t *p=(volatile uint8_t *)dst;
 size_t i;for(i=0;i<length;i++)p[i]=value;
}
static void bbn_bytes_copy(void *dst,const void *src,size_t length){
 volatile uint8_t *d=(volatile uint8_t *)dst;
 const volatile uint8_t *s=(const volatile uint8_t *)src;
 size_t i;for(i=0;i<length;i++)d[i]=s[i];
}
static int bbn_bytes_compare(const void *first,const void *second,size_t length){
 const volatile uint8_t *a=(const volatile uint8_t *)first;
 const volatile uint8_t *b=(const volatile uint8_t *)second;
 size_t i;for(i=0;i<length;i++)if(a[i]!=b[i])return 1;
 return 0;
}


static const uint8_t bbn_magic[4]={'B','B','J','2'}, bbn_done[4]={'D','O','N','E'};
static uint32_t bbn_rd32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void bbn_wr32(uint8_t*p,uint32_t n){p[0]=(uint8_t)n;p[1]=(uint8_t)(n>>8);p[2]=(uint8_t)(n>>16);p[3]=(uint8_t)(n>>24);}
static uint32_t bbn_crc_add(uint32_t c,const uint8_t*p,size_t n){size_t i;unsigned j;
 for(i=0;i<n;i++){c^=p[i];for(j=0;j<8;j++)c=(c>>1)^(0xedb88320u & (0u-(c&1u)));}return c;}
static uint32_t bbn_crc(const uint8_t*p,size_t n){return ~bbn_crc_add(~0u,p,n);}
/* No caller may accidentally use an unset bbn_address or incomplete vtable. */
static int bbn_bound(const bbn_io *io,int writing){
 return io && io->base!=0u && io->base!=BBN_BASE_UNASSIGNED &&
   io->base<=0x00100000u-BBN_REGION &&
   io->base%BBN_SECTOR==0u && io->read &&
   (!writing || (io->erase4k && io->program));
}
static uint32_t bbn_address(const bbn_io *io,int slot,uint32_t offset){return io->base+(uint32_t)slot*BBN_SLOT+offset;}
static uint32_t bbn_mapped(size_t offset){return (uint32_t)(offset<BBN_FIRST? BBN_HEADER+offset: BBN_SECTOR+offset-BBN_FIRST);}
static int bbn_rd(const bbn_io *io,int slot,uint32_t off,uint8_t *data,size_t n){
 return io->read(io->ctx,bbn_address(io,slot,off),data,n)==0?BBN_OK:BBN_IO;
}
static int bbn_pg(const bbn_io *io,int slot,uint32_t off,const uint8_t *data,size_t n){
 if(!n||n>BBN_PAGE||off+n>BBN_SLOT||off/BBN_PAGE!=(off+(uint32_t)n-1u)/BBN_PAGE)return BBN_BAD;
 if((off<BBN_SECTOR&&off+n>BBN_SECTOR-BBN_PAGE)||
    (off<BBN_SLOT&&off+n>BBN_SLOT-BBN_PAGE))return BBN_BAD;
 return io->program(io->ctx,bbn_address(io,slot,off),data,n)==0?BBN_OK:BBN_IO;
}
typedef struct {int valid,blank;uint32_t gen;size_t len;} bbn_probe;
static int bbn_probe_slot(const bbn_io *io,int slot,const uint8_t bank[32],bbn_probe *out){
 uint8_t h[BBN_HEADER],buf[32];uint32_t c=~0u;size_t i,n;
 bbn_bytes_fill(out,0,sizeof(*out));out->blank=1;
 /* Scan ALL 8 KiB before ever declaring a slot unused; prevents accidental
  * erasure of an occupied but unrecognised vendor sector. */
 for(i=0;i<BBN_SLOT;i+=sizeof(buf)){
  if(bbn_rd(io,slot,(uint32_t)i,buf,sizeof(buf))!=BBN_OK)return BBN_IO;
  for(n=0;n<sizeof(buf);n++)if(buf[n]!=0xffu){out->blank=0;break;}
 }
 if(out->blank)return BBN_OK;
 if(bbn_rd(io,slot,0u,h,sizeof(h))!=BBN_OK)return BBN_IO;
 if(bbn_bytes_compare(h,bbn_magic,4)||bbn_bytes_compare(h+60,bbn_done,4)||bbn_bytes_compare(h+20,bank,32)||
    bbn_rd32(h+16)!=bbn_crc(h,16))return BBN_OK;
 for(i=52;i<60;i++)if(h[i]!=0xffu)return BBN_OK;
 out->len=(size_t)bbn_rd32(h+4);out->gen=bbn_rd32(h+8);
 if(out->len<56u||out->len>BBN_CAP)return BBN_OK;
 /* Loader's sector-end scan windows must remain erased. */
 for(i=0;i<BBN_SLOT;i+=BBN_SECTOR){
  size_t j;
  for(j=BBN_SECTOR-BBN_PAGE;j<BBN_SECTOR;j+=sizeof(buf)){
   if(bbn_rd(io,slot,(uint32_t)(i+j),buf,sizeof(buf))!=BBN_OK)return BBN_IO;
   for(n=0;n<sizeof(buf);n++)if(buf[n]!=0xffu)return BBN_OK;
  }
 }
 for(i=0;i<out->len;i+=sizeof(buf)){
  n=out->len-i;if(n>sizeof(buf))n=sizeof(buf);
  if(bbn_rd(io,slot,bbn_mapped(i),buf,n)!=BBN_OK)return BBN_IO;
  c=bbn_crc_add(c,buf,n);
 }
 if((~c)!=bbn_rd32(h+12))return BBN_OK;
 out->valid=1;
 return BBN_OK;
}
static int bbn_latest(const bbn_probe *a,const bbn_probe *b){
 uint32_t d;
 if(!a->valid&&!b->valid)return -1;
 if(!a->valid)return 1;if(!b->valid)return 0;
 d=b->gen-a->gen;
 return d!=0u && d<0x80000000u?1:0;
}
/* Load may revisit both slots to fall back when a more recent record has an
 * authenticated envelope but semantically invalid BBP1 contents. */
static int bbn_load_slot(const bbn_io *io,int slot,const bbn_probe *p,uint8_t *out,
                     const uint8_t bank[32],bbn_validate validate,void *ctx){
 size_t i,n;uint8_t h[BBN_HEADER];
 for(i=0;i<p->len;i+=32u){
  n=p->len-i;if(n>32u)n=32u;
  if(bbn_rd(io,slot,bbn_mapped(i),out+i,n)!=BBN_OK)return BBN_IO;
 }
 if(bbn_rd(io,slot,0u,h,sizeof(h))!=BBN_OK)return BBN_IO;
 if(bbn_bytes_compare(h,bbn_magic,4)||bbn_bytes_compare(h+60,bbn_done,4)||bbn_rd32(h+4)!=p->len||
   bbn_rd32(h+8)!=p->gen||bbn_crc(out,p->len)!=bbn_rd32(h+12))return BBN_VERIFY;
 if(bbn_bytes_compare(out,"BBP1",4)||bbn_rd32(out+12)!=p->gen||
   !validate(out,p->len,bank,ctx))return BBN_VERIFY;
 return BBN_OK;
}
__attribute__((used,noinline)) int bbn_load(const bbn_io *io,uint8_t *out,size_t capacity,size_t *written,
             const uint8_t bank[32],bbn_validate validate,void *ctx){
 bbn_probe a,b;int r,k,other;
 if(written)*written=0;
 if(!bbn_bound(io,0)||!out||!written||!bank||!validate)return BBN_BAD;
 if((r=bbn_probe_slot(io,0,bank,&a))!=BBN_OK)return r;
 if((r=bbn_probe_slot(io,1,bank,&b))!=BBN_OK)return r;
 k=bbn_latest(&a,&b);if(k<0)return BBN_EMPTY;
 if(capacity<(k?b.len:a.len))return BBN_CAPACITY;
 r=bbn_load_slot(io,k,k?&b:&a,out,bank,validate,ctx);
 if(r==BBN_OK){*written=k?b.len:a.len;return BBN_OK;}
 if(r==BBN_IO)return r;
 other=1-k;
 if((other?b.valid:a.valid)&&capacity>=(other?b.len:a.len)){
  r=bbn_load_slot(io,other,other?&b:&a,out,bank,validate,ctx);
  if(r==BBN_OK){*written=other?b.len:a.len;return BBN_OK;}
 }
 return BBN_VERIFY;
}
__attribute__((used,noinline)) int bbn_save(const bbn_io *io,const uint8_t *project,size_t length,const uint8_t bank[32],
             bbn_validate validate,void *ctx){
 bbn_probe a,b,verify;int r,k,target;uint8_t h[BBN_HEADER],scratch[32];size_t i,n;
 if(!bbn_bound(io,1)||!project||!bank||!validate)return BBN_BAD;
 if(length<56u||length>BBN_CAP)return BBN_CAPACITY;
 if(bbn_bytes_compare(project,"BBP1",4)||!validate(project,length,bank,ctx))return BBN_BAD;
 if((r=bbn_probe_slot(io,0,bank,&a))!=BBN_OK)return r;
 if((r=bbn_probe_slot(io,1,bank,&b))!=BBN_OK)return r;
 k=bbn_latest(&a,&b);
 /* The newest project generation must advance (wrap-safe); never overwrite
  * the inactive slot with a stale RAM snapshot that cannot become current. */
 if(k>=0){
  uint32_t delta=bbn_rd32(project+12)-(k?b.gen:a.gen);
  if(delta==0u||delta>=0x80000000u)return BBN_BAD;
 }
 /* Initial allocation is forbidden unless ALL 16KiB are erased; that does
  * NOT establish vendor ownership and is not a substitute for approval. */
 if(k<0 && (!a.blank||!b.blank))return BBN_CLAIM;
 target=k<0?0:1-k;
 /* Preserve newest valid copy while touching only the inactive 8KiB slot. */
 for(i=0;i<2;i++)if(io->erase4k(io->ctx,bbn_address(io,target,(uint32_t)i*BBN_SECTOR))!=0)return BBN_IO;
 for(i=0;i<length;i+=32u){
  n=length-i;if(n>32u)n=32u;
  if((r=bbn_pg(io,target,bbn_mapped(i),project+i,n))!=BBN_OK)return r;
  if((r=bbn_rd(io,target,bbn_mapped(i),scratch,n))!=BBN_OK)return r;
  if(bbn_bytes_compare(scratch,project+i,n))return BBN_VERIFY;
 }
 bbn_bytes_fill(h,0xff,sizeof(h));bbn_bytes_copy(h,bbn_magic,4);bbn_wr32(h+4,(uint32_t)length);
 bbn_wr32(h+8,bbn_rd32(project+12));bbn_wr32(h+12,bbn_crc(project,length));
 bbn_wr32(h+16,bbn_crc(h,16));bbn_bytes_copy(h+20,bank,32);
 if((r=bbn_pg(io,target,0,h,32))!=BBN_OK)return r;
 if((r=bbn_pg(io,target,32,h+32,28))!=BBN_OK)return r;
 if((r=bbn_rd(io,target,0,scratch,32))!=BBN_OK)return r;
 if(bbn_bytes_compare(scratch,h,32))return BBN_VERIFY;
 if((r=bbn_rd(io,target,32,scratch,28))!=BBN_OK)return r;
 if(bbn_bytes_compare(scratch,h+32,28))return BBN_VERIFY;
 /* COMMIT must be the final write. Incomplete saves never become winners. */
 if((r=bbn_pg(io,target,60,bbn_done,4))!=BBN_OK)return r;
 if((r=bbn_probe_slot(io,target,bank,&verify))!=BBN_OK)return r;
 return verify.valid && verify.len==length && verify.gen==bbn_rd32(project+12)?BBN_OK:BBN_VERIFY;
}
