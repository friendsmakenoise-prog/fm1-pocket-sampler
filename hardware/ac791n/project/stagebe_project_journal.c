#include "stagebe_project_journal.h"
#define BBU_STAGE "BBJP"
#define BBU_COMMIT "DONE"
static uint32_t g32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static uint16_t g16(const uint8_t*p){return (uint16_t)((uint16_t)p[0]|((uint16_t)p[1]<<8));}
static void p32(uint8_t*p,uint32_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);}
static void p16(uint8_t*p,uint16_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);}
static uint32_t crc_add(uint32_t c,const uint8_t*p,size_t n){size_t i;unsigned k;for(i=0;i<n;i++){c^=p[i];for(k=0;k<8;k++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}return c;}
static uint32_t crc(const uint8_t*p,size_t n){return ~crc_add(~0u,p,n);}
static int eq(const uint8_t*a,const uint8_t*b,size_t n){size_t i;uint8_t x=0;for(i=0;i<n;i++)x|=(uint8_t)(a[i]^b[i]);return !x;}
static void cp(uint8_t*d,const uint8_t*s,size_t n){volatile uint8_t*p=d;size_t i;for(i=0;i<n;i++)p[i]=s[i];}
static void fill(uint8_t*p,size_t n,uint8_t x){size_t i;for(i=0;i<n;i++)p[i]=x;}
static int is_ff(const uint8_t*p,size_t n){size_t i;for(i=0;i<n;i++)if(p[i]!=255u)return 0;return 1;}
static uint32_t base(int slot){return BBU_BASE+(uint32_t)slot*BBU_SLOT;}
static int valid_io(const bbu_io*io,int w){return io&&io->read&&(!w||(io->erase&&io->program));}
static int in_region(uint32_t off,uint32_t len){return off>=BBU_BASE&&off<=BBU_END&&len<=BBU_END-off;}
static int rd(const bbu_io*io,uint32_t off,uint8_t*d,uint32_t n){return in_region(off,n)&&io->read(io->ctx,off,d,n)==0?0:-1;}
static int er(const bbu_io*io,uint32_t off){return io->write_approved&&off%BBU_SECTOR==0u&&in_region(off,BBU_SECTOR)&&io->erase(io->ctx,off)==0?0:-1;}
static int wr(const bbu_io*io,uint32_t off,const uint8_t*d,uint32_t n){return io->write_approved&&n&&n<=256u&&((off&255u)+n)<=256u&&in_region(off,n)&&io->program(io->ctx,off,d,n)==0?0:-1;}
static int is_song(const bbu_io*io,const uint8_t*p,size_t n){return n>=56u&&n<=BBU_MAX_SONG&&
 (eq(p,(const uint8_t*)"BBP1",4u)||eq(p,(const uint8_t*)"BBP2",4u))&&
 eq(p+20u,io->legacy_bank_sha,32u);}
typedef struct {int state;uint32_t generation;uint16_t size;uint32_t check;} slot_state;
/* states 0 all FF; 1 committed+body CRC; 2 interrupted owned; 3 foreign;
 * 4 bank mismatch; 5 I/O error. Strict blank scan prevents erasing unclaimed data.
 */
static int inspect(const bbu_io*io,int slot,slot_state*s){
 uint8_t h[64],mark[4],chunk[128];uint32_t off=base(slot),c=~0u;size_t i,k,n;
 s->state=0;s->generation=0;s->size=0;s->check=0;
 if(rd(io,off,h,64u))return s->state=5,BBU_IO;
 if(is_ff(h,64u)){
  for(i=64u;i<BBU_SLOT;i+=sizeof(chunk)){
   k=BBU_SLOT-i;if(k>sizeof(chunk))k=sizeof(chunk);
   if(rd(io,off+(uint32_t)i,chunk,(uint32_t)k))return s->state=5,BBU_IO;
   if(!is_ff(chunk,k))return s->state=3,BBU_FOREIGN;
  }return BBU_OK;
 }
 if(!eq(h,(const uint8_t*)BBU_STAGE,4u))return s->state=3,BBU_FOREIGN;
 /* A torn first-page program retains the ownership marker but may lack a
  * complete header CRC. Keep the prior slot loadable, and allow this owned
  * INCOMPLETE target to be retried on the next SAVE. */
 if(h[4]!=1u||h[5]!=(uint8_t)slot||h[6]!=0u||h[7]!=0u||
    g32(h+60u)!=crc(h,60u))return s->state=2,BBU_OK;
 if(!eq(h+20u,io->actual_bank_sha,32u))return s->state=4,BBU_BANK;
 n=g16(h+8u);if(n<56u||n>BBU_MAX_SONG)return s->state=2,BBU_OK;
 s->generation=g32(h+12u);s->size=(uint16_t)n;s->check=g32(h+16u);
 if(rd(io,off+128u,mark,4u))return s->state=5,BBU_IO;
 if(!eq(mark,(const uint8_t*)BBU_COMMIT,4u))return s->state=2,BBU_OK;
 for(i=0;i<n;i+=sizeof(chunk)){
  k=n-i;if(k>sizeof(chunk))k=sizeof(chunk);
  if(rd(io,off+BBU_PAYLOAD_OFFSET+(uint32_t)i,chunk,(uint32_t)k))return s->state=5,BBU_IO;
  c=crc_add(c,chunk,k);
 }
 if((~c)!=s->check)return s->state=2,BBU_OK;
 s->state=1;return BBU_OK;
}
static int scan(const bbu_io*io,slot_state*s){int k,rc;for(k=0;k<2;k++){
 rc=inspect(io,k,&s[k]);if(rc)return rc;
 }return BBU_OK;}
static int choose(const slot_state*s){uint32_t delta;
 if(s[0].state!=1&&s[1].state!=1)return -1;
 if(s[0].state!=1)return 1;
 if(s[1].state!=1)return 0;
 delta=s[1].generation-s[0].generation;
 return delta!=0u&&delta<0x80000000u?1:0;
}
/* Monotonic project generation across power cycles without loading the old
 * song into musical RAM; refuses foreign data or unknown bank.
 * This is READ-ONLY. The caller updates its RAM counter BEFORE a new snapshot.
 */
int bbu_next_generation(const bbu_io*io,uint32_t*next){
 slot_state s[2];int rc,k;
 if(!valid_io(io,0)||!next)return BBU_INVALID;
 rc=scan(io,s);if(rc)return rc;
 k=choose(s);
 if(k<0){*next=1u;return BBU_OK;}
 if(s[k].generation==0xffffffffu)return BBU_STALE;
 *next=s[k].generation+1u;return BBU_OK;
}
int bbu_load(const bbu_io*io,uint8_t*song,size_t cap,size_t*written){
 slot_state s[2];int latest,step,k,rc;uint32_t off;uint8_t h[56];size_t n;
 if(written)*written=0u;
 if(!valid_io(io,0)||!song||!written)return BBU_INVALID;
 /* Read recovery is more permissive than erase: an unfamiliar/corrupt
  * second slot must never conceal a separately authenticated first slot.
  * SAVE still refuses to overwrite that foreign slot. */
 {int j;for(j=0;j<2;j++){
   rc=inspect(io,j,&s[j]);
   if(rc==BBU_IO)return rc;
 }}
 latest=choose(s);if(latest<0)return s[0].state==3||s[1].state==3?BBU_FOREIGN:BBU_EMPTY;
 for(step=0;step<2;step++){
  k=step?1-latest:latest;if(s[k].state!=1)continue;
  n=s[k].size;if(n>cap)continue;
  off=base(k);
  if(rd(io,off+BBU_PAYLOAD_OFFSET,song,(uint32_t)n)||!is_song(io,song,n)||
    g32(song+12u)!=s[k].generation||crc(song,n)!=s[k].check)continue;
  if(rd(io,off,h,56u)||!eq(h,(const uint8_t*)BBU_STAGE,4u))continue;
  *written=n;return BBU_OK;
 }
 return BBU_INVALID;
}
int bbu_save(const bbu_io*io,const uint8_t*song,size_t n){
 slot_state s[2];uint32_t gen,sum,off;uint8_t h[64],chunk[128],commit[4];
 size_t i,k;int current,target,rc;
 if(!valid_io(io,1)||!song)return BBU_INVALID;
 if(!io->write_approved)return BBU_LOCKED;
 if(!is_song(io,song,n))return BBU_INVALID;
 rc=scan(io,s);if(rc)return rc;
 /* Stage BE preservation fix: the old journal could erase a FOREIGN second slot
  * when the first was committed.  Never erase Sloop projects, unknown data,
  * or a bank-mismatched BBJP slot, irrespective of which copy is current. */
 if(s[0].state==3||s[1].state==3)return BBU_FOREIGN;
 if(s[0].state==4||s[1].state==4)return BBU_BANK;
 gen=g32(song+12u);current=choose(s);target=current<0?0:1-current;
 if(current>=0){uint32_t d=gen-s[current].generation;
  if(d==0u||d>=0x80000000u)return BBU_STALE;}
 sum=crc(song,n);off=base(target);
 /* Erase ONLY the non-current copy, sector by sector; never touch other area. */
 if(er(io,off)||er(io,off+BBU_SECTOR))return BBU_IO;
 fill(h,sizeof(h),0u);cp(h,(const uint8_t*)BBU_STAGE,4u);h[4]=1u;h[5]=(uint8_t)target;
 p16(h+8u,(uint16_t)n);p32(h+12u,gen);p32(h+16u,sum);
 cp(h+20u,io->actual_bank_sha,32u);p32(h+60u,crc(h,60u));
 if(wr(io,off,h,sizeof(h)))return BBU_IO; /* Claim slot BEFORE writing payload */
 for(i=0;i<n;i+=256u){k=n-i;if(k>256u)k=256u;
  if(wr(io,off+BBU_PAYLOAD_OFFSET+(uint32_t)i,song+i,(uint32_t)k))return BBU_IO;
 }
 /* Read back data through driver and validate CRC BEFORE COMMIT. */
 {uint32_t c=~0u;for(i=0;i<n;i+=sizeof(chunk)){
  k=n-i;if(k>sizeof(chunk))k=sizeof(chunk);
  if(rd(io,off+BBU_PAYLOAD_OFFSET+(uint32_t)i,chunk,(uint32_t)k))return BBU_IO;
  c=crc_add(c,chunk,k);
 }if((~c)!=sum)return BBU_IO;}
 cp(commit,(const uint8_t*)BBU_COMMIT,4u);
 if(wr(io,off+128u,commit,4u))return BBU_IO;
 if(inspect(io,target,&s[target])!=BBU_OK||s[target].state!=1||s[target].check!=sum)return BBU_IO;
 return BBU_OK;
}
