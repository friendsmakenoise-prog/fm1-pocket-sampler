#include "b237_filter.h"
#include <assert.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
static uint32_t rng=239;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
static double sine(unsigned mode,unsigned res,unsigned idx,double freq){b237_filter s={0};double a=0,b=0; b237_prepare(&s,mode,idx,res);for(unsigned i=0;i<88200;i++){int32_t x=(int32_t)(1000000*sin(2*3.141592653589793*freq*i/44100));int64_t y=b237_run(&s,x);if(i>=44100){a+=(double)x*x;b+=(double)y*y;}}return 10*log10(b/a);}
int main(void){unsigned long n=0;int64_t worst=0;
 for(unsigned m=1;m<=2;m++)for(unsigned r=1;r<=4;r++)for(unsigned k=0;k<=20;k++){
  b237_filter s={0};b237_prepare(&s,m,k,r);
  for(unsigned i=0;i<16384;i++){int64_t x=i<4096?((i&1)?67108863:-67108864):i<8192?(int32_t)(next()>>5)-67108864:i<12288?33554432:0;int64_t y=b237_run(&s,x);assert(y>=-134217728 && y<=134217727);n++;}
  b237_prepare(&s,0,k,r);for(unsigned i=0;i<512;i++){int64_t x=(int32_t)next();int64_t y=b237_run(&s,x);if(i>=256)assert(x==y);n++;}
  memset(&s,0,sizeof s);b237_prepare(&s,m,k,r);for(unsigned i=0;i<512;i++)b237_run(&s,0);
  b237_run(&s,1000000);for(unsigned i=0;i<65536;i++){int64_t y=b237_run(&s,0);if(y<0)y=-y;if(i>=64512&&y>worst)worst=y;n++;}
 }
 b237_filter bank[6]={{0}};
 for(unsigned b=0;b<4096;b++)for(unsigned c=0;c<6;c++){b237_prepare(&bank[c],next()%3,next()%21,1+next()%4);for(unsigned i=0;i<64;i++){int64_t x=(int32_t)(next()>>5)-67108864;int64_t y=b237_run(&bank[c],x);assert(y>=-134217728 && y<=134217727);n++;}}
 printf("%lu sample steps, residual %lld, state %zu B\n",n,(long long)worst,sizeof(b237_filter));assert(worst<2048);
 double lp=sine(1,4,20,1000),hp=sine(2,4,20,1000),q=sine(1,4,10,sqrt(16000*35));printf("LP extreme at 1k %.2f dB; HP extreme at 1k %.2f dB; LP mid cutoff %.2f dB\n",lp,hp,q);assert(lp<-50 && hp<-50 && q>9);
}
