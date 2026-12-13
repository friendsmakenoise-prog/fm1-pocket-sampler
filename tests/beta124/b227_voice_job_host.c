#include "b227_voice_job.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static uint32_t rng=0xb227u;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
int main(void){
 unsigned count=0,fail=0,ok=0;
 for(unsigned alg=0;alg<32;alg++)for(unsigned fb=0;fb<8;fb++){
  uint8_t p[155]={0};
  bb_msfa_voice_t ref={0},live={0};
  b227_voice_job_t job;
  memset(&job,0xa5,sizeof job);
  for(unsigned op=0;op<6;op++){
   uint8_t *o=p+21*op;
   for(unsigned i=0;i<8;i++)o[i]=next()%100;
   o[0]=99;o[4]=99;o[16]=85+next()%15;
   o[8]=next()%100;o[9]=next()%100;o[10]=next()%100;
   o[11]=next()%4;o[12]=next()%4;o[13]=next()%8;o[14]=next()%4;o[15]=next()%8;
   o[17]=next()%2;o[18]=next()%32;o[19]=next()%100;o[20]=next()%15;
  }
  p[134]=alg;p[135]=fb;
  bb_msfa_voice_init(&ref,p,48,100);bb_msfa_voice_init(&live,p,48,100);
  for(unsigned i=0;i<96;i++){
   int32_t expected[BB_MSFA_N],actual[BB_MSFA_N];
   if(i==64){bb_msfa_voice_keyup(&ref);bb_msfa_voice_keyup(&live);}
   bb_msfa_voice_compute(&ref,expected);
   bb_msfa_voice_t before=live;
   b227_prepare(&job,&live);
   switch(i%4){
   case 0: /* no worker execution */ b227_fallback(&live,actual);fail++;break;
   case 1: /* simulated partial/invalid result, worker already stopped */
    memset(&job.voice,0x5a,sizeof job.voice);memset(job.out,0xcc,sizeof job.out);
    assert(!memcmp(&before,&live,sizeof live));b227_fallback(&live,actual);fail++;break;
   case 2: /* complete but untrusted or late result, discarded */
    b227_compute(&job);assert(!memcmp(&before,&live,sizeof live));
    b227_fallback(&live,actual);fail++;break;
   default:
    b227_compute(&job);assert(!memcmp(&before,&live,sizeof live));
    b227_commit(&job,&live,actual);ok++;break;
   }
   assert(!memcmp(expected,actual,sizeof actual));
   assert(!memcmp(&ref,&live,sizeof live));
   count++;
  }
 }
 printf("%u blocks; %u committed, %u discarded/fallback; %u samples matched; job %zu bytes, voice %zu bytes\n",count,ok,fail,count*BB_MSFA_N,sizeof(b227_voice_job_t),sizeof(bb_msfa_voice_t));
 return 0;
}
