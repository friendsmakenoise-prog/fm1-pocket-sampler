#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "b269_profile.h"
#include "b237_filter.h"
b269_profile b269_stats;
static uint32_t mock_ticks,prepare_count,half_count,last_start,footer_count,text_count;
uint32_t b269_host_ticks(void){uint32_t t=mock_ticks;mock_ticks+=96;return t;}
void b265_prepare(void){++prepare_count;}
void b251_begin_half(uint32_t start){++half_count;last_start=start;}
void b265_footer(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t c,uint32_t z){(void)p;(void)sy;(void)x;(void)y;(void)s;(void)c;(void)z;++footer_count;}
void bb903_text(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t c,uint32_t z){(void)p;(void)sy;(void)x;(void)y;(void)s;(void)c;(void)z;++text_count;}
void bb212_num(char *p,uint32_t v){snprintf(p,5,"%04u",v>9999?9999:v);}
extern void b269_prepare(void),b269_begin_half(uint32_t);
extern int64_t b269_filter(b237_filter *,int64_t);
extern void b269_footer(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
int main(void){
    memset(&b269_stats,0xff,sizeof(b269_stats));b269_prepare();assert(prepare_count==1 && !b269_stats.halves && !b269_stats.shown_bad);
    b237_filter a[6]={{0}},b[6]={{0}};uint32_t rng=1,expected=0,calls=0;
    mock_ticks=UINT32_MAX-50u; /* timer wrap */
    for(unsigned h=0;h<64;h++){
        b269_begin_half(h+123);assert(last_start==h+123);
        for(unsigned c=0;c<6;c++){unsigned mode=1+(h+c)%2,res=1+(h+c)%4,index=(h+c)%21;b237_prepare(&a[c],mode,index,res);b237_prepare(&b[c],mode,index,res);}
        for(unsigned i=0;i<256;i++)for(unsigned c=0;c<6;c++){
            rng=rng*1664525u+1013904223u;int64_t x=(int32_t)rng;
            int64_t ref=b237_run(&a[c],x),got=b269_filter(&b[c],x);
            assert(ref==got && !memcmp(&a[c],&b[c],sizeof(a[c])));
            if(calls++%67==0)++expected;
        }
    }
    assert(calls==98304 && expected==1468 && half_count==64);
    b269_begin_half(999);assert(b269_stats.shown_samples==expected && b269_stats.shown_ticks==expected*96 && !b269_stats.shown_bad);
    assert(b269_average_us(&b269_stats)==((expected*96/64)*67)/24);
    assert(b269_stats.halves==1 && b269_stats.samples==0);
    for(unsigned i=0;i<64;i++){b269_begin_half(i);}
    assert(b269_stats.shown_samples==0 && b269_average_us(&b269_stats)==0);
    b269_record(&b269_stats,B269_MAX_TICKS+1u);assert(b269_stats.bad==1 && b269_stats.samples==0);
    b269_stats.samples=B269_MAX_SAMPLES;b269_record(&b269_stats,12);assert(b269_stats.samples==B269_MAX_SAMPLES);
    b269_footer(0,208,75,220,"HPEK",0,1);assert(footer_count==1 && text_count==4);
    b269_stats.shown_bad=1;b269_footer(0,208,75,220,"HPEK",0,1);assert(footer_count==2 && text_count==5);
    b269_footer(0,208,100,220,"x",0,1);assert(footer_count==3 && text_count==5);
    printf("PASS: %u exact kernel output/state comparisons; %u sampled calls; timer wrap; 64-half rollover; bypass window; count and tick rejection; footer delegation\n",calls,expected);
    return 0;
}
