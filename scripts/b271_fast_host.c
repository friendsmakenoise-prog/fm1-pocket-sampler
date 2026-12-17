#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#include "b271_fast.h"
static uint32_t seed=123456789;
static uint32_t rnd(void){seed=seed*1664525u+1013904223u;return seed;}
static int64_t random64(void){uint64_t h=rnd(),l=rnd();return (int64_t)((h<<32)|l);}
static unsigned long long fast,slow,clamps;
static unsigned pos_sat,neg_sat;
static void compare(b237_filter *a,b237_filter *b,int64_t x){
    if(a->wet==32768 && a->want && a->want==a->mode)++fast;else ++slow;
    int64_t ref=b237_run(a,x),got=b271_filter(b,x);
    assert(ref==got && !memcmp(a,b,sizeof(*a)));
    if(ref==134217727)++pos_sat;
    if(ref== -134217728)++neg_sat;
}
static void clamp_check(int64_t x){
    int32_t e=-1,y=b237_limit(x>>20),got=b271_output(x,&e);
    assert(b271_input(x)==b237_sample(x));
    assert(got==y && e==((y==134217727||y== -134217728)?0:(int32_t)((uint64_t)x&1048575u)));
    ++clamps;
}
int main(void){
    const int64_t edges[]={INT64_MIN,INT64_MIN+1,INT64_MAX-1,INT64_MAX,0,-1,1,
    -67108865,-67108864,-67108863,67108862,67108863,67108864,
    -INT64_C(4294967297),-INT64_C(4294967296),-INT64_C(4294967295),INT64_C(4294967295),INT64_C(4294967296),INT64_C(4294967297),
    -(INT64_C(1)<<47)-1,-(INT64_C(1)<<47),-(INT64_C(1)<<47)+1,-(INT64_C(1)<<47)+1048575,-(INT64_C(1)<<47)+1048576,
    (INT64_C(1)<<47)-1048577,(INT64_C(1)<<47)-1048576,(INT64_C(1)<<47)-1,(INT64_C(1)<<47),(INT64_C(1)<<47)+1};
    for(unsigned i=0;i<sizeof(edges)/sizeof(*edges);++i)clamp_check(edges[i]);
    for(unsigned i=0;i<1000000;i++){clamp_check(random64());clamp_check(random64()>>16);}
    /* Every table entry, full-wet and ramp-up/down, input extremes, silence,
       bounded musical samples, and live coefficient changes. */
    for(unsigned mode=1;mode<=2;mode++)for(unsigned res=1;res<=4;res++)for(unsigned idx=0;idx<21;idx++){
        b237_filter a,b;memset(&a,0,sizeof(a));memset(&b,0,sizeof(b));
        b237_prepare(&a,mode,idx,res);b237_prepare(&b,mode,idx,res);
        for(unsigned i=0;i<4096;i++){
            if(i==1024||i==2048){unsigned j=(idx+i/1024)%21;b237_prepare(&a,mode,j,res);b237_prepare(&b,mode,j,res);}
            if(i==3072){b237_prepare(&a,3-mode,idx,res);b237_prepare(&b,3-mode,idx,res);}
            if(i==3840){b237_prepare(&a,0,idx,res);b237_prepare(&b,0,idx,res);}
            int64_t x=i<256?0:i%11==0?edges[i%(sizeof(edges)/sizeof(*edges))]:i%3==0?(int32_t)rnd():((int32_t)rnd()>>6);
            compare(&a,&b,x);
        }
        /* Extreme yet bounded reachable-domain histories, coefficients from
           the real table. Verify clipping and residual clearing too. */
        for(unsigned i=0;i<2048;i++){
            memset(&a,0,sizeof(a));a.wet=32768;a.mode=a.want=mode;a.index=idx;a.res=res;a.live=b237_table[mode-1][res-1][idx];
            a.x1=(int32_t)rnd()>>5;a.x2=(int32_t)rnd()>>5;
            a.y1=(int32_t)rnd()>>4;a.y2=(int32_t)rnd()>>4;a.error=(int32_t)(rnd()&1048575u);
            memcpy(&b,&a,sizeof(a));compare(&a,&b,random64());
        }
    }
    assert(fast>0&&slow>0&&pos_sat>0&&neg_sat>0);
    printf("PASS: %llu exact kernel output/state comparisons (%llu fast, %llu fallback); %llu clamp/residual comparisons; positive saturation %u, negative saturation %u\n",fast+slow,fast,slow,clamps,pos_sat,neg_sat);
    return 0;
}
