#include "b237_filter.h"
b237_filter bb237_filter_bank[6];
uint8_t bb237_res;
/* Called only for a requested filter or a nonzero wet transition. */
int64_t b237_run(b237_filter *s,int64_t input){
    int32_t wet=s->wet,target,x,y;
    if(!wet && !s->want){s->mode=0;return input;}
    x=b237_sample(input);
    if(!wet && s->mode!=s->want){
        s->mode=s->want;
        if(s->mode){s->live=b237_table[s->mode-1][s->res-1][s->index];s->x1=s->x2=x;s->y1=s->y2=s->mode==1?x:0;s->error=0;}
    }
    target=s->want && s->mode==s->want?32768:0;
    if(wet<target){wet+=128;if(wet>target)wet=target;}
    else if(wet>target){wet-=128;if(wet<target)wet=target;}
    s->wet=(uint16_t)wet;
    if(!wet){s->mode=0;return input;}
    {int32_t folded=x+s->x2+(s->mode==1?2*s->x1:-2*s->x1);
     int64_t acc=(int64_t)s->live.b*folded-(int64_t)s->live.a1*s->y1-(int64_t)s->live.a2*s->y2+s->error;
     y=b237_limit(acc>>20);
     s->error=(y==134217727||y== -134217728)?0:(int32_t)((uint64_t)acc&1048575u);}
    s->x2=s->x1;s->x1=x;s->y2=s->y1;s->y1=y;
    if(wet==32768)return y;
    /* Input is clamped for the transition only, and bypass stays exact. */
    return (int64_t)x+(((int64_t)y-x)*wet>>15);
}
