#ifndef B237_FILTER_H
#define B237_FILTER_H
#include <stdint.h>
/* Fixed-point, symmetric-numerator biquad; coefficients Q20. */
typedef struct { int32_t b,a1,a2; } b237_coeff;
#include "b237_coeff.h"
typedef struct { int32_t x1,x2,y1,y2,error; b237_coeff live; uint16_t wet; uint8_t mode,want,index,res; } b237_filter;
static inline int32_t b237_limit(int64_t x){return x>134217727?134217727:x< -134217728?-134217728:(int32_t)x;}
static inline int32_t b237_sample(int64_t x){return x>67108863?67108863:x< -67108864?-67108864:(int32_t)x;}
static inline int32_t b237_slew(int32_t a,int32_t b){int32_t d=b-a;return a+(d>=0?(d+3)/4:-((-d+3)/4));}
static inline void b237_prepare(b237_filter *s,unsigned mode,unsigned index,unsigned res){
    s->want=(uint8_t)mode;s->index=(uint8_t)index;s->res=(uint8_t)res;
    if(mode && s->mode==mode){const b237_coeff *c=&b237_table[mode-1][res-1][index];
        s->live.b=b237_slew(s->live.b,c->b);s->live.a1=b237_slew(s->live.a1,c->a1);s->live.a2=b237_slew(s->live.a2,c->a2);}
}
static inline int64_t b237_run(b237_filter *s,int64_t input){
    int32_t x=b237_sample(input),wet=s->wet,target,y,d;
    if(!wet && s->mode!=s->want){
        s->mode=s->want;
        if(s->mode){s->live=b237_table[s->mode-1][s->res-1][s->index];s->x1=s->x2=x;s->y1=s->y2=s->mode==1?x:0;s->error=0;}
    }
    target=s->want && s->mode==s->want?32767:0;
    d=target-wet;if(d){int32_t step=d/32;wet+=step?step:(d>0?1:-1);s->wet=(uint16_t)wet;}
    if(!wet){s->mode=0;return input;}
    /* Symmetric b0=b2, b1=+/-2*b0 saves two multiplies. All sums fit
       signed 32-bit at the input clamp; 64-bit accumulator has ample margin. */
    {int32_t folded=x+s->x2+(s->mode==1?2*s->x1:-2*s->x1);
     int64_t acc=(int64_t)s->live.b*folded-(int64_t)s->live.a1*s->y1-(int64_t)s->live.a2*s->y2+s->error;
     y=b237_limit(acc>>20);
     s->error=(y==134217727||y== -134217728)?0:(int32_t)(acc-(int64_t)y*1048576);}
    s->x2=s->x1;s->x1=x;s->y2=s->y1;s->y1=y;
    return input+(((int64_t)y-x)*wet>>15);
}
#endif
