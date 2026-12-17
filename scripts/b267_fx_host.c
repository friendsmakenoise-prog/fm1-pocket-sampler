#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#include "b267_insert.c"
uint8_t bb75_enabled[6],bb75_mode[6],bb76_rem[6],bb761_bits=10,bb76_hold_frames=8,bb74_delay[6];
uint16_t bb75_alpha[6],bb75_wet[6],bb751_bass_alpha_live,bb76_wet[6];
int32_t bb75_pole[6],bb76_held[6],bb162_crush_target[6],bb77_frame_send;
uint32_t bb761_peak[6],bb77_active,bb77_tail;
extern int64_t b267_reference(uint32_t,int64_t);
#define FIELDS(X) X(bb237_res) X(bb237_filter_bank) X(bb75_enabled) X(bb75_mode) X(bb76_rem) X(bb761_bits) X(bb76_hold_frames) X(bb74_delay) X(bb75_alpha) X(bb75_wet) X(bb751_bass_alpha_live) X(bb76_wet) X(bb75_pole) X(bb76_held) X(bb162_crush_target) X(bb77_frame_send) X(bb761_peak) X(bb77_active) X(bb77_tail)
#define FIELD(n) __typeof__(n) n;
typedef struct { FIELDS(FIELD) } state;
static state snapshot(void){state s;memset(&s,0,sizeof s);
#define GET(n) memcpy(&s.n,&n,sizeof n);
 FIELDS(GET)
 return s;
}
static void restore(const state *s){
#define PUT(n) memcpy(&n,&s->n,sizeof n);
 FIELDS(PUT)
}
static uint32_t rng=0x214def38;
static uint32_t rnd(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static unsigned long long comparisons;
static void compare(uint32_t ch,int64_t in){
 state before=snapshot();int64_t a=b267_reference(ch,in);state expected=snapshot();restore(&before);
 int64_t b=b267_insert(ch,in);state actual=snapshot();
 if(a!=b||memcmp(&expected,&actual,sizeof actual)){fprintf(stderr,"Mismatch at %llu channel %u input %lld\n",comparisons,ch,(long long)in);assert(0);}
 ++comparisons;
}
static void clipcheck(int64_t x){
 const uint32_t lims[]={8388608u,67108864u};
 for(unsigned i=0;i<2;i++){int64_t l=lims[i];int32_t expected=(int32_t)(x>=l?l-1:x< -l?-l:x);assert(b267_clip(x,lims[i])==expected);}
}
int main(void){
 const int64_t edges[]={INT64_MIN,INT64_MIN+1,INT64_MAX,INT64_MAX-1,-4294967297LL,-4294967296LL,-4294967295LL,-2147483649LL,-2147483648LL,-67108865,-67108864,-67108863,-8388609,-8388608,-8388607,-1,0,1,8388606,8388607,8388608,67108862,67108863,67108864,2147483647,2147483648LL,4294967295LL,4294967296LL,4294967297LL};
 for(unsigned i=0;i<sizeof edges/sizeof *edges;i++){clipcheck(edges[i]);for(unsigned c=0;c<8;c++)compare(c,edges[i]);}
 for(unsigned i=0;i<1000000;i++){uint64_t u=(uint64_t)rnd()<<32;u|=rnd();int64_t x;memcpy(&x,&u,8);clipcheck(x);}
 printf("PASS: 2,000,058 clamp comparisons, signed 64-bit boundaries and random values\n");
 /* Run each filter character, including Legacy, with continuous states,
  * wet enable/disable/release, LP/HP switches, crusher and delay changes. */
 for(unsigned res=0;res<=4;res++){
  state zero={0};restore(&zero);bb237_res=(uint8_t)res;bb761_bits=10;bb76_hold_frames=8;
  for(unsigned frame=0;frame<40000;frame++){
   if(frame%257==0){bb761_bits=(uint8_t)(4+rnd()%13);bb76_hold_frames=(uint8_t)(1+rnd()%32);
    for(unsigned c=0;c<6;c++){
     unsigned mode=rnd()%3;bb75_enabled[c]=mode!=0;bb75_mode[c]=mode?mode:1;bb75_alpha[c]=(uint16_t)(1+rnd()%32767);
     if(res)b237_prepare(&bb237_filter_bank[c],mode,rnd()%21,res);
     bb162_crush_target[c]=(rnd()%3)?(int32_t)(rnd()%32768):0;
     bb74_delay[c]=(rnd()%3)?(uint8_t)(rnd()%101):0;
    }
   }
   bb77_frame_send=0;
   for(unsigned c=0;c<6;c++){
    int64_t x=(int32_t)rnd()/8;
    if(frame%19==0)x=0;else if(frame%97==0)x=edges[8+rnd()%18];
    compare(c,x);
   }
  }
 }
 printf("PASS: %llu exact insert output and complete state comparisons (all six buses, all five filter characters, FX ramps, send accumulation, invalid channels)\n",comparisons);
 return 0;
}
