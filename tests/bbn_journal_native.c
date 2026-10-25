/* Mac/host-only NOR simulation; NEVER connects to FM-1 hardware. */
#include "bbn_journal.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FLASH_SIZE 0x40000u
#define BASE 0x20000u
static uint8_t mem[FLASH_SIZE];
static uint8_t bank[32];
static unsigned operations;
static int fail_at=-1;
static int tear_commit=0;
static unsigned erases, programs;

static int read_bytes(void *ctx,uint32_t addr,uint8_t*out,size_t n){
 (void)ctx;if(addr>FLASH_SIZE||n>FLASH_SIZE-addr)return -1;
 memcpy(out,mem+addr,n);return 0;
}
static int operation_failure(void){
 if(fail_at>=0 && operations++==(unsigned)fail_at)return 1;
 if(fail_at<0)operations++;
 return 0;
}
static int erase_sector(void *ctx,uint32_t addr){
 (void)ctx;
 if(addr<BASE || addr+4096u>BASE+BBN_REGION || addr%4096u)return -1;
 if(operation_failure())return -1;
 memset(mem+addr,0xff,4096);erases++;return 0;
}
static int program_bytes(void *ctx,uint32_t addr,const uint8_t *in,size_t n){
 size_t i;
 (void)ctx;
 if(!n||n>256||addr<BASE||addr+n>BASE+BBN_REGION || addr/256u!=(addr+(uint32_t)n-1u)/256u)return -1;
 if(operation_failure())return -1;
 if(n==4 && !memcmp(in,"DONE",4) && tear_commit>0){
  for(i=0;i<(size_t)tear_commit;i++)mem[addr+i]&=in[i];
  return -1;
 }
 for(i=0;i<n;i++)if((mem[addr+i]&in[i])!=in[i])return -1;
 for(i=0;i<n;i++)mem[addr+i]&=in[i];
 programs++;return 0;
}
static bbn_io io={NULL,BASE,read_bytes,erase_sector,program_bytes};
static uint32_t rd32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void wr32(uint8_t*p,uint32_t x){p[0]=(uint8_t)x;p[1]=(uint8_t)(x>>8);p[2]=(uint8_t)(x>>16);p[3]=(uint8_t)(x>>24);}
static uint32_t crc(const uint8_t *p,size_t n){uint32_t c=~0u;size_t i;int j;
 for(i=0;i<n;i++){c^=p[i];for(j=0;j<8;j++)c=(c>>1)^(0xedb88320u&(0u-(c&1u)));}return ~c;}
static void make_record(uint8_t *d,size_t len,uint32_t gen,int seed){
 size_t i,at=56;uint16_t section_lengths[7];
 if(len<168||len>7616){fprintf(stderr,"BAD FIXTURE\n");exit(1);}
 memset(d,0,len);memcpy(d,"BBP1",4);d[4]=1;d[6]=56;wr32(d+8,(uint32_t)len);wr32(d+12,gen);
 memcpy(d+20,bank,32);d[52]=7;
 section_lengths[0]=(uint16_t)(len-56u-7u*4u-5u-78u);
 section_lengths[1]=section_lengths[2]=section_lengths[3]=section_lengths[5]=section_lengths[6]=1;
 section_lengths[4]=78;
 for(i=0;i<7;i++){
  size_t j,n=section_lengths[i];d[at]=(uint8_t)(i+1);d[at+2]=(uint8_t)n;d[at+3]=(uint8_t)(n>>8);at+=4;
  for(j=0;j<n;j++)d[at+j]=(uint8_t)(i==4?0:(seed+(int)i*19+(int)j*7)&255);
  at+=n;
 }
 if(at!=len){fprintf(stderr,"BAD SIZE\n");exit(1);}wr32(d+16,crc(d,len));
}
static int validate_record(const uint8_t*d,size_t n,const uint8_t expected[32],void*ctx){
 size_t at=56;int i;uint8_t copy[7616];uint32_t want;
 (void)ctx;
 if(n<56 || n>7616||memcmp(d,"BBP1",4)||d[4]!=1||d[5]||d[6]!=56||d[7]||
    rd32(d+8)!=n||d[52]!=7||d[53]||d[54]||d[55]||memcmp(d+20,expected,32))return 0;
 memcpy(copy,d,n);want=rd32(d+16);memset(copy+16,0,4);
 if(crc(copy,n)!=want)return 0;
 for(i=1;i<=7;i++){
  size_t len;
  if(at+4>n||d[at]!=i||d[at+1])return 0;
  len=(size_t)d[at+2]|((size_t)d[at+3]<<8);at+=4;
  if(!len||at+len>n)return 0;
  if(i==5&&len!=78)return 0;
  at+=len;
 }
 return at==n;
}
static void check(int c,const char *name){if(!c){fprintf(stderr,"FAIL: %s\n",name);exit(1);}printf("PASS: %s\n",name);}
static int guards(void){uint32_t slot,sector,i;for(slot=0;slot<2;slot++)for(sector=0;sector<2;sector++)
 for(i=0xf00;i<0x1000;i++)if(mem[BASE+slot*BBN_SLOT+sector*BBN_SECTOR+i]!=0xff)return 0;
 return 1;}
int main(void){
 uint8_t first[512],second[762],third[7616],out[7616],old[BBN_REGION],corrupt_bank[32];
 size_t n;int rc,cut;
 memset(mem,0xff,sizeof(mem));
 for(unsigned i=0;i<32;i++)bank[i]=(uint8_t)(i*5+11);
 make_record(first,sizeof(first),100,17);make_record(second,sizeof(second),101,19);
 make_record(third,sizeof(third),102,23);
 io.base=BBN_BASE_UNASSIGNED;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_BAD,"No default flash address; fail closed");
 io.base=0u;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_BAD,"Zero flash base rejected");
 io.base=0x00100000u;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_BAD,"Outside-1MiB flash rejected");
 io.base=BASE;
 check(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)==BBN_EMPTY,"Empty store is distinguishable");
 mem[BASE+BBN_SLOT+400]=0x00;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_CLAIM,"Unknown pre-existing data refuses erase");
 mem[BASE+BBN_SLOT+400]=0xff;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_OK,"First save commits BBP1");
 check(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)==BBN_OK&&n==sizeof(first)&&!memcmp(out,first,n),"First project power-cycle load");
 check(guards(),"OTA scan guard pages remain erased");
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_BAD,"Stale generation cannot replace current song");
 memcpy(old,mem+BASE,BBN_REGION);
 for(cut=0;cut<29;cut++){
  memcpy(mem+BASE,old,BBN_REGION);fail_at=cut;operations=0;
  rc=bbn_save(&io,second,sizeof(second),bank,validate_record,NULL);
  if(rc==BBN_OK){fprintf(stderr,"FAIL: unexpected success after operation %d\n",cut);return 1;}
  fail_at=-1;operations=0;
  if(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)!=BBN_OK||n!=sizeof(first)||memcmp(out,first,n)){fprintf(stderr,"FAIL: rollback after operation %d\n",cut);return 1;}
 }
 for(cut=1;cut<=3;cut++){
  memcpy(mem+BASE,old,BBN_REGION);fail_at=-1;tear_commit=cut;
  rc=bbn_save(&io,second,sizeof(second),bank,validate_record,NULL);
  if(rc==BBN_OK){fprintf(stderr,"FAIL: torn commit %d accepted\n",cut);return 1;}
  tear_commit=0;
  if(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)!=BBN_OK||n!=sizeof(first)||memcmp(out,first,n)){fprintf(stderr,"FAIL: torn commit %d rolled back badly\n",cut);return 1;}
 }
 check(1,"29 failed-operation boundaries preserve previous project");
 check(1,"3 partially written commit markers preserve previous project");
 memcpy(mem+BASE,old,BBN_REGION);fail_at=-1;
 check(bbn_save(&io,second,sizeof(second),bank,validate_record,NULL)==BBN_OK,"Second copy commits");
 check(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)==BBN_OK&&n==sizeof(second)&&!memcmp(out,second,n),"Newest copy recalled");
 mem[BASE+BBN_SLOT+BBN_HEADER+24]^=0x01;
 check(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)==BBN_OK&&n==sizeof(first)&&!memcmp(out,first,n),"Bad newest CRC falls back to older copy");
 memcpy(corrupt_bank,bank,32);corrupt_bank[0]^=1;
 check(bbn_load(&io,out,sizeof(out),&n,corrupt_bank,validate_record,NULL)==BBN_EMPTY,"Incorrect A/B/C bank rejected");
 check(bbn_save(&io,third,sizeof(third),corrupt_bank,validate_record,NULL)==BBN_BAD,"Wrong bank input cannot write");
 check(bbn_save(&io,third,sizeof(third),bank,validate_record,NULL)==BBN_OK,"Max 7616-byte record fits guards");
 check(bbn_load(&io,out,sizeof(out),&n,bank,validate_record,NULL)==BBN_OK&&n==sizeof(third)&&!memcmp(out,third,n),"Full project recall matches byte-for-byte");
 check(guards(),"Four protected pages untouched at max capacity");
 check(bbn_save(&io,third,sizeof(third)+1,bank,validate_record,NULL)==BBN_CAPACITY,"Oversized project blocked before erase");
 /* Physical address lock: if the device integration is not explicitly wired,
  * save returns BBN_BAD rather than guessing a sector. */
 io.program=NULL;
 check(bbn_save(&io,first,sizeof(first),bank,validate_record,NULL)==BBN_BAD,"No write callback means no write permission");
 printf("STAGE N: native NOR journal engine checks complete; HARDWARE WRITES DISABLED.\n");
 return 0;
}
