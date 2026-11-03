/* Host NOR simulator for the real Beta 1.0.1 ownership/recovery policy. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../hardware/ac791n/project/stagebf_onecopy.h"
static uint8_t memory[BF_SLOTS][BF_SLOT_BYTES];
static int erase_count=0,program_count=0,fail_program=0,fail_read=0;
uint32_t bf_address(uint8_t slot){return slot<BF_SLOTS?BF_BASE+(uint32_t)slot*BF_SLOT_BYTES:0u;}
uint32_t bf_crc32(uint32_t running,const uint8_t *b,size_t n){uint32_t c=~running;size_t i;unsigned k;
 for(i=0;i<n;i++){c^=b[i];for(k=0;k<8;k++)c=(c>>1)^((0u-(c&1u))&0xedb88320u);}return ~c;}
static int index_of(uint32_t off,uint32_t n,uint32_t*slot,uint32_t*inner){
 uint32_t d;if(off<BF_BASE||off>=BF_END||n==0u)return -1;
 d=off-BF_BASE;*slot=d/BF_SLOT_BYTES;*inner=d%BF_SLOT_BYTES;
 return *slot<BF_SLOTS&&n<=BF_SLOT_BYTES-*inner?0:-1;}
int bf_slot_valid(const bf_store*s,uint8_t slot,uint32_t*c){(void)s;(void)c;
 if(slot>=BF_SLOTS)return -1;
 return memory[slot][0]=='B'&&memory[slot][1]=='B'&&memory[slot][2]=='F'&&memory[slot][3]=='1'&&memory[slot][512]==0x44?1:0;}
static int rd(void*ctx,uint32_t off,uint8_t*d,uint32_t n){uint32_t s,k;(void)ctx;
 if(fail_read||!d||index_of(off,n,&s,&k))return -1;
 memcpy(d,memory[s]+k,n);return 0;}
static int er(void*ctx,uint32_t off){uint32_t s,k;(void)ctx;
 if((off&(BF_SECTOR-1u))||index_of(off,BF_SECTOR,&s,&k))return -1;
 memset(memory[s]+k,255,BF_SECTOR);erase_count++;return 0;}
static int prog(void*ctx,uint32_t off,const uint8_t*p,uint32_t n){uint32_t s,k,i;(void)ctx;
 if(fail_program||n>256u||((off&255u)+n)>256u||index_of(off,n,&s,&k))return -1;
 for(i=0;i<n;i++)if((uint8_t)(memory[s][k+i]&p[i])!=p[i])return -1;
 for(i=0;i<n;i++){memory[s][k+i]&=p[i];}
 program_count++;return 0;}
#include "beta100_abc_policy.c"
#include "beta101_abc_recovery.c"
#define CHECK(cond) do{if(!(cond)){fprintf(stderr,"FAIL line %d %s\n",__LINE__,#cond);return 1;}}while(0)
int main(void){bf_store s={0};uint8_t snapshot[64],expected[16];
 s.read=rd;s.erase4k=er;s.program=prog;s.write_enabled=1;
 memset(memory,255,sizeof(memory));
 CHECK(beta101_slot_state(&s,0)==B100_EMPTY);
 CHECK(beta101_slot_state(&s,1)==B100_EMPTY);
 /* Foreign, incomplete data is strictly protected. */
 memory[1][789]=0x77;
 CHECK(beta101_slot_state(&s,1)==B100_FOREIGN);
 memcpy(snapshot,memory[1],sizeof snapshot);
 CHECK(beta101_erase_and_mark(0,BF_BASE-4096u,er,prog)!=0);
 CHECK(beta101_erase_and_mark(0,BF_END,er,prog)!=0);
 CHECK(beta101_erase_and_mark(0,BF_BASE+64u,er,prog)!=0);
 CHECK(memcmp(snapshot,memory[1],sizeof snapshot)==0);
 /* Single-copy first erase immediately writes a durable claim marker. */
 CHECK(beta101_erase_and_mark(0,bf_address(0),er,prog)==0);
 CHECK(erase_count==1 && program_count==1);
 CHECK(beta101_slot_state(&s,0)==B101_INTERRUPTED);
 beta101_marker(expected,0);
 CHECK(memcmp(memory[0]+B101_MARK_OFFSET,expected,B101_MARK_BYTES)==0);
 /* No tag is written on subsequent sector erase. */
 CHECK(beta101_erase_and_mark(0,bf_address(0)+BF_SECTOR,er,prog)==0);
 CHECK(program_count==1);
 CHECK(beta101_slot_state(&s,0)==B101_INTERRUPTED);
 /* Valid committed BBF1 header wins over the recovery marker. */
 memcpy(memory[0],"BBF1",4);memory[0][512]=0x44;
 CHECK(beta101_slot_state(&s,0)==B100_OWNED_VALID);
 memory[0][512]=0x55;CHECK(beta101_slot_state(&s,0)==B101_INTERRUPTED);
 memory[0][B101_MARK_OFFSET+7]^=1u;
 CHECK(beta101_slot_state(&s,0)==B100_FOREIGN);
 /* If programming marker fails after an erase, no false ownership. */
 fail_program=1;
 CHECK(beta101_erase_and_mark(0,bf_address(2),er,prog)!=0);
 CHECK(beta101_slot_state(&s,2)==B100_EMPTY);
 fail_program=0;
 fail_read=1;CHECK(beta101_slot_state(&s,0)==B100_IO_ERROR);
 CHECK(beta101_slot_state(&s,3)==B100_IO_ERROR);
 puts("PASS Beta 1.0.1: A/B/C marker, valid-priority, foreign lock, interruption, IO, and physical bounds");
 return 0;
}
