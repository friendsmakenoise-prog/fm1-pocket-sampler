/* C host harness for real beta100_slot_classify.c logic. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../../hardware/ac791n/project/stagebf_onecopy.h"
static uint8_t sectors[3][BF_SLOT_BYTES];static int fail_read=0;
uint32_t bf_address(uint8_t slot){return slot<3?BF_BASE+(uint32_t)slot*BF_SLOT_BYTES:0;}
int bf_slot_valid(const bf_store*f,uint8_t slot,uint32_t*crc){(void)f;(void)crc;
  return sectors[slot][0]=='B'&&sectors[slot][1]=='B'&&
         sectors[slot][2]=='F'&&sectors[slot][3]=='1'&&
         sectors[slot][512]==0x44?1:0;
}
static int rd(void*c,uint32_t off,uint8_t*dst,uint32_t len){unsigned slot,i;(void)c;
 if(fail_read||off<BF_BASE||len!=256)return -1;
 off-=BF_BASE;slot=off/BF_SLOT_BYTES;i=off%BF_SLOT_BYTES;
 if(slot>=3||i>BF_SLOT_BYTES-len)return -1;
 memcpy(dst,sectors[slot]+i,len);return 0;
}
#include "beta100_abc_policy.c"
#define CHECK(x) do{if(!(x)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#x);return 1;}}while(0)
int main(void){bf_store f={0};f.read=rd;memset(sectors,0xff,sizeof sectors);
 CHECK(beta100_slot_classify(&f,0)==B100_EMPTY);
 CHECK(beta100_slot_classify(&f,1)==B100_EMPTY);
 CHECK(beta100_slot_classify(&f,3)==B100_IO_ERROR);
 sectors[1][790]=7;CHECK(beta100_slot_classify(&f,1)==B100_FOREIGN);
 sectors[2][0]='B';sectors[2][1]='B';sectors[2][2]='F';sectors[2][3]='1';
 sectors[2][512]=0x44;CHECK(beta100_slot_classify(&f,2)==B100_OWNED_VALID);
 sectors[2][512]=0x45;CHECK(beta100_slot_classify(&f,2)==B100_FOREIGN);
 fail_read=1;CHECK(beta100_slot_classify(&f,0)==B100_IO_ERROR);
 puts("PASS Beta 1.0.0: blank, owned, foreign, truncated, and read error all classified");return 0;}
