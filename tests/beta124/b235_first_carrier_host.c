#include "bboy_msfa_core.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
void ref_bb_msfa_voice_init(bb_msfa_voice_t *,const uint8_t *,uint8_t,uint8_t);
void ref_bb_msfa_voice_keyup(bb_msfa_voice_t *);
void ref_bb_msfa_voice_compute(bb_msfa_voice_t *,int32_t *);
void ref_test_render(int32_t *,bb_msfa_op_t *,uint8_t,int32_t *,int);
void test_render(int32_t *,bb_msfa_op_t *,uint8_t,int32_t *,int);
static uint32_t rng=235u;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
int main(void){
 unsigned long blocks=0,raw=0;
 for(unsigned alg=0;alg<32;alg++)for(unsigned fb=0;fb<8;fb++)for(unsigned mask=0;mask<64;mask++){
  bb_msfa_op_t a[6]={0},b[6];int32_t f[2]={0},g[2]={0},x[64]={0},y[64];
  memset(y,0xa5,sizeof y);
  for(unsigned j=0;j<6;j++){a[j].phase=(int32_t)next();a[j].freq=(int32_t)(next()%1048576u);a[j].gain_out=(mask&(1u<<j))?16777216:0;a[j].level_in=(mask&(1u<<j))?14*(1<<24):0;}
  memcpy(b,a,sizeof a);ref_test_render(x,a,alg,f,fb?8-fb:16);test_render(y,b,alg,g,fb?8-fb:16);
  assert(!memcmp(x,y,sizeof x));assert(!memcmp(a,b,sizeof a));assert(!memcmp(f,g,sizeof f));raw++;
 }
 for(unsigned alg=0;alg<32;alg++)for(unsigned fb=0;fb<8;fb++)for(unsigned variant=0;variant<4;variant++){
  uint8_t p[155]={0};bb_msfa_voice_t a={0},b={0};
  for(unsigned j=0;j<6;j++){
   uint8_t *o=p+21*j;for(unsigned k=0;k<8;k++)o[k]=next()%100;
   o[0]=99;o[4]=99;o[7]=0;o[16]=variant==0?0:variant==1?(j%2?99:0):85+next()%15;
   o[8]=next()%100;o[9]=next()%100;o[10]=next()%100;o[11]=next()%4;o[12]=next()%4;o[13]=next()%8;o[14]=next()%4;o[15]=next()%8;o[17]=next()%2;o[18]=next()%32;o[19]=next()%100;o[20]=next()%15;
  }
  p[134]=alg;p[135]=fb;uint8_t note=36+next()%60,vel=1+next()%127;
  ref_bb_msfa_voice_init(&a,p,note,vel);bb_msfa_voice_init(&b,p,note,vel);assert(!memcmp(&a,&b,sizeof a));
  for(unsigned j=0;j<128;j++){
   int32_t x[64],y[64];memset(y,0x55,sizeof y);
   if(j==64){ref_bb_msfa_voice_keyup(&a);bb_msfa_voice_keyup(&b);}
   ref_bb_msfa_voice_compute(&a,x);bb_msfa_voice_compute(&b,y);
   assert(!memcmp(x,y,sizeof x));assert(!memcmp(&a,&b,sizeof a));blocks++;
  }
 }
 printf("%lu full voice blocks + %lu raw routing blocks, %lu samples, no differences\n",blocks,raw,(blocks+raw)*64);return 0;
}
