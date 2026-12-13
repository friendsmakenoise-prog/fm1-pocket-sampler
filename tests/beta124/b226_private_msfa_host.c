#include "bboy_msfa_core.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
void ref_bb_msfa_voice_init(bb_msfa_voice_t *,const uint8_t *,uint8_t,uint8_t);
void ref_bb_msfa_voice_keyup(bb_msfa_voice_t *);
void ref_bb_msfa_voice_compute(bb_msfa_voice_t *,int32_t *);
#define BLOCKS 96
typedef struct { bb_msfa_voice_t state[BLOCKS], initial; int32_t out[BLOCKS][64]; bb_msfa_scratch_t scratch; } trial;
static trial jobs[2];
static void *run(void *arg){
 trial *t=arg; bb_msfa_voice_t v=t->initial; int32_t out[64];
 memset(&t->scratch,0xa5,sizeof(t->scratch));
 for(unsigned i=0;i<BLOCKS;i++){
  if(i==64)bb_msfa_voice_keyup(&v);
  bb_msfa_voice_compute_private(&v,out,&t->scratch);
  assert(!memcmp(out,t->out[i],sizeof out));
  assert(!memcmp(&v,&t->state[i],sizeof v));
 }
 return 0;
}
static uint32_t rnd=12345;static uint32_t next(void){rnd=rnd*1664525u+1013904223u;return rnd;}
int main(void){
 unsigned long count=0;
 for(unsigned alg=0;alg<32;alg++)for(unsigned fb=0;fb<8;fb++){
  for(unsigned lane=0;lane<2;lane++){
   uint8_t p[155]={0};bb_msfa_voice_t v={0},w={0};
   for(unsigned op=0;op<6;op++){
    uint8_t *o=p+21*op;
    for(unsigned j=0;j<8;j++)o[j]=next()%100;
    o[0]=99;o[4]=99;o[16]=85+next()%15;
    o[8]=next()%100;o[9]=next()%100;o[10]=next()%100;
    o[11]=next()%4;o[12]=next()%4;o[13]=next()%8;o[14]=next()%4;o[15]=next()%8;
    o[17]=next()%2;o[18]=next()%32;o[19]=next()%100;o[20]=next()%15;
   }
   p[134]=(alg+lane*11)%32;p[135]=fb;
   ref_bb_msfa_voice_init(&v,p,48+lane*12,100);
   bb_msfa_voice_init(&w,p,48+lane*12,100);
   assert(!memcmp(&v,&w,sizeof v));jobs[lane].initial=w;
   for(unsigned i=0;i<BLOCKS;i++){
    int32_t out[64];
    if(i==64){ref_bb_msfa_voice_keyup(&v);bb_msfa_voice_keyup(&w);}
    ref_bb_msfa_voice_compute(&v,jobs[lane].out[i]);
    bb_msfa_voice_compute(&w,out);
    assert(!memcmp(out,jobs[lane].out[i],sizeof out));
    assert(!memcmp(&v,&w,sizeof v));
    jobs[lane].state[i]=v;
   }
  }
  pthread_t a,b;
  assert(!pthread_create(&a,0,run,&jobs[0]));
  assert(!pthread_create(&b,0,run,&jobs[1]));
  assert(!pthread_join(a,0));assert(!pthread_join(b,0));
  count+=2*BLOCKS;
 }
 printf("%lu blocks per path, %lu sample comparisons per path; wrapper and threaded paths matched\n",count,count*64);
 return 0;
}
