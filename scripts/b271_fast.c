#include "b271_fast.h"
/* Fully wet, stable-mode path only. All initialisation, wet ramps,
 * mode changes and bypass stay in the original linked implementation. */
int64_t b271_filter(b237_filter *s,int64_t input){
    if(s->wet!=32768 || !s->want || s->mode!=s->want)
        return b237_run(s,input);
    int32_t x=b271_input(input);
    int32_t x1=s->x1,y1=s->y1;
    int32_t folded=x+s->x2+(s->mode==1?2*x1:-2*x1);
    int64_t acc=(int64_t)s->live.b*folded-(int64_t)s->live.a1*y1-(int64_t)s->live.a2*s->y2+s->error;
    int32_t y=b271_output(acc,&s->error);
    s->x2=x1;s->x1=x;s->y2=y1;s->y1=y;
    return y;
}
