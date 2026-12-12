#include "b237_filter.h"
#include <assert.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
static uint32_t rng=237;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
int main(void){
 unsigned long long n=0; double worst=0;
 for(unsigned m=1;m<=2;m++)for(unsigned r=1;r<=4;r++)for(unsigned k=0;k<=20;k++){
  b237_filter s={0}; b237_prepare(&s,m,k,r);
  for(unsigned i=0;i<16384;i++){
   int64_t x=i<4096?((i&1)?67108863:-67108864):i<8192?(int32_t)(next()>>5)-67108864:i<12288?33554432:0;
   int64_t y=b237_run(&s,x); assert(y>=-268435456 && y<=268435456);n++;
  }
  b237_prepare(&s,0,k,r);for(unsigned i=0;i<2048;i++){int64_t x=(int32_t)next();int64_t y=b237_run(&s,x);if(i>1024)assert(x==y);n++;}
  assert(s.wet==0);
 }
 /* All channels, changing cutoff, Q and direction including bypass. */
 b237_filter bank[6]={{0}};
 for(unsigned b=0;b<4096;b++)for(unsigned c=0;c<6;c++){
   b237_prepare(&bank[c],next()%3,next()%21,1+next()%4);
   for(unsigned i=0;i<64;i++){int64_t x=(int32_t)(next()>>5)-67108864;int64_t y=b237_run(&bank[c],x);assert(y>=-268435456 && y<=268435456);n++;}
 }
 /* Confirm finite impulse response/decay at all coefficient settings.
    Fixed-point limit cycles can exist; small bounded residue only. */
 for(unsigned m=1;m<=2;m++)for(unsigned r=1;r<=4;r++)for(unsigned k=0;k<=20;k++){
  b237_filter s={0};b237_prepare(&s,m,k,r);for(unsigned i=0;i<2048;i++)b237_run(&s,0);
  b237_run(&s,1000000);int64_t max=0;for(unsigned i=0;i<65536;i++){int64_t y=b237_run(&s,0);if(i>=64512){if(y<0)y=-y;if(y>max)max=y;}n++;}
  if(max>worst)worst=max;
 }
 printf("%llu sample steps; 168 coefficient settings; worst residual %.0f bus units; state %zu bytes\n",n,worst,sizeof(b237_filter));
 assert(worst<2048);
 return 0;
}
