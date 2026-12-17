#include <stdint.h>
#include "b269_profile.h"
#include "b237_filter.h"
/* Exact FM851 aliases, assigned by the isolated linker. No CPU1 state touched. */
extern b269_profile b269_stats;
extern void b265_prepare(void);
extern void b251_begin_half(uint32_t);
extern void b265_footer(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
extern void bb903_text(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
extern void bb212_num(char *,uint32_t);
#ifdef B269_HOST
extern uint32_t b269_host_ticks(void);
#define TICKS() b269_host_ticks()
#else
#define TICKS() (*(volatile uint32_t *)(uintptr_t)0x10804u)
#endif
void __attribute__((noinline,used)) b269_prepare(void){
    b269_reset(&b269_stats);
    b265_prepare();
}
void __attribute__((noinline,used)) b269_begin_half(uint32_t start){
    b251_begin_half(start); /* preserve original deadline reference */
    b269_next_half(&b269_stats);
}
int64_t __attribute__((noinline,used)) b269_filter(b237_filter *s,int64_t input){
    if(!b269_sample_due(&b269_stats))return b237_run(s,input);
    uint32_t t=TICKS();
    int64_t y=b237_run(s,input);
    uint32_t elapsed=TICKS()-t;
    b269_record(&b269_stats,elapsed);
    return y;
}
void __attribute__((noinline,used)) b269_footer(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    b265_footer(px,sy,x,y,s,color,scale);
    /* Only the original HPEK label call is redirected here. Keep dual-core
     * status and voice peak in their original locations. No redraw requests. */
    if(x!=75)return;
    if(b269_stats.shown_bad){bb903_text(px,sy,8,211,"RES PROFILE INVALID",0xffe0u,1);return;}
    char cost[5],count[5];
    bb212_num(cost,b269_average_us(&b269_stats));bb212_num(count,b269_stats.shown_samples);
    bb903_text(px,sy,8,211,"RES AVG",0x94b5u,1);
    bb903_text(px,sy,62,211,cost,0xffffu,1);
    bb903_text(px,sy,92,211,"US N",0x94b5u,1);
    bb903_text(px,sy,122,211,count,0xffffu,1);
}
