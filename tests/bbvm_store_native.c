#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include "bbvm_store.h"
#define K 16
static struct {uint8_t b[BBVM_ITEM];uint16_t n;int used;} kv[K];
static uint16_t id_for(unsigned slot,unsigned part){return (uint16_t)(slot*8u+part+1u);}
static int fail_after=-1,writes=0,torn=0;
static int read_item(void *ctx,uint16_t id,uint8_t*out,uint16_t cap){(void)ctx;
 if(id<1u||id>16u)return -1;
 if(!kv[id-1].used)return -404;
 if(kv[id-1].n>cap)return -1;
 memcpy(out,kv[id-1].b,kv[id-1].n);return (int)kv[id-1].n;
}
static int write_item(void *ctx,uint16_t id,const uint8_t*buf,uint16_t n){(void)ctx;
 if(id<1u||id>16u||n>BBVM_ITEM)return -1;
 if(fail_after>=0&&writes++>=fail_after){if(torn){kv[id-1].used=1;
   kv[id-1].n=(uint16_t)(n/2);memcpy(kv[id-1].b,buf,n/2);}
  return -1;}
 kv[id-1].used=1;kv[id-1].n=n;memcpy(kv[id-1].b,buf,n);return n;
}
static int validate(const uint8_t*p,size_t n,const uint8_t bank[32],void*ctx){
 (void)ctx;return n>=56u && memcmp(p,"BBP1",4)==0 && memcmp(p+20,bank,32)==0;
}
static bbvm_io io;static uint8_t actual[32],legacy[32],src[BBVM_MAX],dst[BBVM_MAX];
static void clear(void){memset(kv,0,sizeof(kv));fail_after=-1;writes=0;torn=0;
 memset(&io,0,sizeof(io));io.approved=BBVM_READY_TOKEN;io.read=read_item;io.write=write_item;
 for(unsigned s=0;s<2;s++)for(unsigned k=0;k<8;k++)io.ids[s][k]=id_for(s,k);
 for(unsigned k=0;k<32;k++){actual[k]=(uint8_t)(k*3u+9u);legacy[k]=(uint8_t)(k*7u+1u);}
}
static void record(uint32_t gen,size_t n){assert(n>=56&&n<=BBVM_MAX);
 memset(src,0x91,n);memcpy(src,"BBP1",4);src[12]=(uint8_t)gen;src[13]=(uint8_t)(gen>>8);
 src[14]=(uint8_t)(gen>>16);src[15]=(uint8_t)(gen>>24);memcpy(src+20,legacy,32);
}
static int load(uint32_t gen,size_t n){size_t got=0;int r=bbvm_load(&io,dst,sizeof(dst),&got,actual,legacy,validate,0);
 if(r==BBVM_OK){assert(got==n);assert((uint32_t)dst[12]+((uint32_t)dst[13]<<8)==(gen&0xffffu));}
 return r;
}
#define PASS(msg) do{printf("PASS %s\n",msg);}while(0)
int main(void){int i;size_t w;
 clear();record(1u,BBVM_MAX);
 io.approved=0;assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_UNBOUND);
 assert(bbvm_load(&io,dst,sizeof(dst),&w,actual,legacy,validate,0)==BBVM_UNBOUND);PASS("unbound callbacks fail closed");
 clear();for(unsigned k=0;k<8;k++)io.ids[1][k]=io.ids[0][k];
 assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_UNBOUND);PASS("duplicate IDs refused");
 clear();io.ids[1][7]=60;assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_UNBOUND);PASS("ID outside user namespace refused");
 clear();record(1u,BBVM_MAX);assert(bbvm_load(&io,dst,sizeof(dst),&w,actual,legacy,validate,0)==BBVM_EMPTY);PASS("empty store distinct from I/O failure");
 assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);assert(load(1u,BBVM_MAX)==BBVM_OK);PASS("full 7616 byte BBP1 save and power cycle");
 assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_BAD);PASS("replayed generation refused");
 record(2u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);assert(load(2u,BBVM_MAX)==BBVM_OK);PASS("second copy wins");
 record(3u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);assert(load(3u,BBVM_MAX)==BBVM_OK);PASS("third save rotates back without erasing live copy");
 for(i=0;i<8;i++){
  clear();record(1u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);
  record(2u,BBVM_MAX);fail_after=i;writes=0;torn=1;
  assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_IO);
  fail_after=-1;assert(load(1u,BBVM_MAX)==BBVM_OK);
 }PASS("8 injected partial writes preserve last valid copy");
 clear();record(1u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);
 record(2u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);
 kv[8+6].b[BBVM_HEAD+2]^=1u;assert(load(1u,BBVM_MAX)==BBVM_OK);PASS("corrupt newest payload falls back to older copy");
 clear();kv[0].used=1;kv[0].n=80;memset(kv[0].b,0x28,80);
 record(1u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_CLAIM);
 assert(kv[0].b[0]==0x28);PASS("foreign occupied VM key not overwritten");
 clear();record(1u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_OK);
 actual[0]^=1u;assert(bbvm_load(&io,dst,sizeof(dst),&w,actual,legacy,validate,0)==BBVM_CLAIM);
 record(2u,BBVM_MAX);assert(bbvm_save(&io,src,BBVM_MAX,actual,legacy,validate,0)==BBVM_CLAIM);PASS("physical sample-bank mismatch blocked");
 clear();record(1u,56u);assert(bbvm_save(&io,src,56,actual,legacy,validate,0)==BBVM_OK);
 assert(load(1u,56)==BBVM_OK);PASS("short record and empty shards validated");
 clear();record(0xfffffffeu,56u);assert(bbvm_save(&io,src,56,actual,legacy,validate,0)==BBVM_OK);
 record(1u,56u);assert(bbvm_save(&io,src,56,actual,legacy,validate,0)==BBVM_OK);PASS("generation wrap advance supported");
 clear();record(1u,56u);src[20]^=4u;assert(bbvm_save(&io,src,56,actual,legacy,validate,0)==BBVM_BAD);PASS("malformed legacy identity refused");
 clear();record(1u,56u);assert(bbvm_save(&io,src,55u,actual,legacy,validate,0)==BBVM_BAD);PASS("undersized BBP1 record refused");
 puts("BBVM host suite PASS");return 0;
}
