#include "../../hardware/ac791n/project/bbx_sample_a_shadow.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t nor[BBX_A_HI-BBX_A_LO];
static uint8_t sample[BBX_A_SAMPLE_BYTES], newer[BBX_A_SAMPLE_BYTES];
static int cut_after=-1,operations=0;
static int allow(uint32_t off,uint32_t n){return off>=BBX_A_LO&&off<=BBX_A_HI&&n<=BBX_A_HI-off;}
static int maybe_cut(void){if(cut_after>=0&&operations++>=cut_after)return -1;return 0;}
static int rd(void*ctx,uint32_t off,uint8_t*p,uint32_t n){(void)ctx;if(!allow(off,n))return -1;memcpy(p,nor+(off-BBX_A_LO),n);return 0;}
static int er(void*ctx,uint32_t off){(void)ctx;if(!allow(off,4096)||off%4096||maybe_cut())return -1;memset(nor+(off-BBX_A_LO),255,4096);return 0;}
static int prog(void*ctx,uint32_t off,const uint8_t*p,uint32_t n){uint32_t i;(void)ctx;
 if(!allow(off,n)||!n||n>256||((off&255)+n)>256||maybe_cut())return -1;
 for(i=0;i<n;i++){uint8_t *d=&nor[off-BBX_A_LO+i];if((*d&p[i])!=p[i])return -1;*d&=p[i];}return 0;
}
#define ASSERT(x) do{if(!(x)){fprintf(stderr,"FAIL %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);}}while(0)
static bbx_a_io io={0,rd,er,prog};
static int write_sample(const uint8_t*data){bbx_a_txn t;uint32_t i;int rc=bbx_a_begin(&t,&io,bbx_a_crc32(0,data,BBX_A_SAMPLE_BYTES));
 if(rc)return rc;
 for(i=0;i<BBX_A_SAMPLE_BYTES;i+=BBX_A_CHUNK){rc=bbx_a_feed(&t,i,data+i,BBX_A_CHUNK);if(rc)return rc;}
 return bbx_a_finish(&t);
}
static void init(void){size_t i;memset(nor,255,sizeof nor);cut_after=-1;operations=0;
 for(i=0;i<sizeof sample;i++){sample[i]=(uint8_t)((i*17+i/33)^0xa5);newer[i]=(uint8_t)((i*31+i/13)^0x5c);}}
int main(void){bbx_a_saved saved;bbx_a_txn t;int cut,failed=0;
 init();ASSERT(bbx_a_scan(&io,&saved)==BBX_A_NONE);
 ASSERT(write_sample(sample)==0);ASSERT(bbx_a_scan(&io,&saved)==0);ASSERT(saved.base==BBX_A_LO);
 ASSERT(write_sample(newer)==0);ASSERT(bbx_a_scan(&io,&saved)==0);ASSERT(saved.base==BBX_A_LO+BBX_A_SLOT_BYTES);
 /* interrupted third generation cannot destroy the latest valid second */
 for(cut=0;cut<2420;cut+=37){
   init();ASSERT(write_sample(sample)==0);ASSERT(write_sample(newer)==0);
   cut_after=cut;operations=0; (void)write_sample(sample);cut_after=-1;
   ASSERT(bbx_a_scan(&io,&saved)==0);
   ASSERT(saved.base==BBX_A_LO+BBX_A_SLOT_BYTES);failed++;
 }
 init();ASSERT(write_sample(sample)==0);
 ASSERT(bbx_a_begin(&t,&io,bbx_a_crc32(0,newer,sizeof newer))==0);
 ASSERT(bbx_a_feed(&t,0,newer,BBX_A_CHUNK)==0);
 ASSERT(bbx_a_feed(&t,0,newer,BBX_A_CHUNK)==BBX_A_ORDER);
 ASSERT(bbx_a_finish(&t)==BBX_A_ABORTED);
 ASSERT(bbx_a_scan(&io,&saved)==0&&saved.base==BBX_A_LO);
 /* tampering after commit must invalidate affected slot; old ROM fallback remains */
 init();ASSERT(write_sample(sample)==0);nor[BBX_A_PAYLOAD_OFF+555]^=1;
 ASSERT(bbx_a_scan(&io,&saved)==BBX_A_NONE);
 ASSERT(!allow(0xA0000,4096));ASSERT(!allow(0xCA000,4096));
 printf("PASS: dual 76,800-byte sample A slots, header-last commit, %d power-cut injection points, CRC corruption, bounds, reorder refusal\n",failed);
 return 0;
}
