/* Real Stage AU transaction C code with deterministic flash simulation.
 * Tests 57-sector invariants, guards, replace, interruption and failure.
 */
#include "bbau_onecopy_tx.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define F 0x93000u
static uint8_t memory[F],valid[3];
static uint32_t erase_count,program_count;
static int fail_erase,fail_prog;
static int memread(void*ctx,uint32_t p,uint8_t*d,uint32_t n){(void)ctx;if(p>F||n>F-p)return -1;memcpy(d,memory+p,n);return 0;}
static int memerase(void*ctx,uint32_t p){(void)ctx;if(p>=F||p&4095u||fail_erase)return -1;memset(memory+p,0xff,4096);erase_count++;return 0;}
static int memprogram(void*ctx,uint32_t p,const uint8_t*d,uint32_t n){uint32_t i;(void)ctx;if(p>=F||n>F-p||fail_prog)return -1;for(i=0;i<n;i++){if((memory[p+i]&d[i])!=d[i])return -1;memory[p+i]&=d[i];}program_count++;return 0;}
static void invalidate(void*ctx,uint8_t slot){(void)ctx;valid[slot]=0;}
static void validate(void*ctx,uint8_t slot){(void)ctx;valid[slot]=1;}
static bbau_io io={0,memread,memerase,memprogram,invalidate,validate,1,1};
static int checks;
#define REQUIRE(x) do{if(!(x)){fprintf(stderr,"STAGE AV C FAIL line %d: %s\n",__LINE__,#x);exit(1);}checks++;}while(0)
static void send(uint8_t slot,const uint8_t *audio,int all){
 bbau_upload up={0};uint32_t i,crc=bbau_crc32(0,audio,BBA_AUDIO);
 REQUIRE(bbau_begin(&up,&io,slot,BBA_AUDIO,crc,1,1,1,0)==0);
 REQUIRE(valid[slot]==0);
 if(!all){REQUIRE(bbau_write(&up,audio,32)==0);bbau_abort(&up);return;}
 for(i=0;i<BBA_AUDIO;i+=32)REQUIRE(bbau_write(&up,audio+i,32)==0);
 REQUIRE(bbau_commit(&up)==0);REQUIRE(bbau_validate(&io,slot)==0);REQUIRE(valid[slot]==1);
}
int main(void){
 uint8_t *old=malloc(BBA_AUDIO),*newb=malloc(BBA_AUDIO),*original_a=malloc(0x13000u),*original_c=malloc(0x13000u);
 bbau_upload up={0};uint32_t i,crc;
 REQUIRE(old&&newb&&original_a&&original_c);
 memset(memory,0xff,sizeof memory);
 for(i=0;i<BBA_AUDIO;i++){old[i]=(uint8_t)(i*17u);newb[i]=(uint8_t)(i*23u+5u);}
 REQUIRE(bbau_base(0)==0x80000u&&bbau_base(1)==0x5a000u&&bbau_base(2)==0x6d000u);
 REQUIRE(bbau_base(3)==0);
 io.write_authorised=0;crc=bbau_crc32(0,old,BBA_AUDIO);
 REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,1,1,1,0)==BBAU_LOCKED&&erase_count==0);
 io.write_authorised=1;
 REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,1,1,0,0)==BBAU_LOCKED&&erase_count==0);
 REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,0,1,1,0)==BBAU_LOCKED);
 REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,1,0,1,0)==BBAU_LOCKED);
 send(0,old,1);send(1,old,1);send(2,old,1);
 REQUIRE(erase_count==57u);
 memcpy(original_a,memory+bbau_base(0),0x13000u);memcpy(original_c,memory+bbau_base(2),0x13000u);
 send(1,newb,1);
 REQUIRE(erase_count==76u);
 REQUIRE(memcmp(memory+bbau_base(0),original_a,0x13000u)==0&&memcmp(memory+bbau_base(2),original_c,0x13000u)==0);
 REQUIRE(memcmp(memory+bbau_base(1)+1024,newb,BBA_AUDIO)==0);
 REQUIRE(bbau_validate(&io,0)==0&&bbau_validate(&io,2)==0);
 send(1,old,0);
 REQUIRE(valid[1]==0&&bbau_validate(&io,1)!=0);
 REQUIRE(memcmp(memory+bbau_base(0),original_a,0x13000u)==0&&memcmp(memory+bbau_base(2),original_c,0x13000u)==0);
 fail_erase=1;REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,1,1,1,0)==BBAU_IO&&valid[1]==0);fail_erase=0;
 fail_prog=1;REQUIRE(bbau_begin(&up,&io,1,BBA_AUDIO,crc,1,1,0,1)==0);
 for(i=0;i<7;i++)REQUIRE(bbau_write(&up,old+i*32,32)==0);
 REQUIRE(bbau_write(&up,old+7*32,32)==BBAU_IO);fail_prog=0;
 REQUIRE(bbau_validate(&io,1)!=0);
 REQUIRE(memcmp(memory+bbau_base(0),original_a,0x13000u)==0&&memcmp(memory+bbau_base(2),original_c,0x13000u)==0);
 printf("STAGE AV ABC ONE-COPY TX: %d assertions PASS, all flash effects bounded; HOST ONLY\n",checks);
 free(old);free(newb);free(original_a);free(original_c);return 0;
}
