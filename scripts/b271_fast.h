#ifndef B271_FAST_H
#define B271_FAST_H
#include "b237_filter.h"
/* Signed high word + unsigned low word avoids generic signed 64-bit comparisons.
 * Target and host both use two's-complement int32_t and arithmetic signed shifts.
 */
static inline int32_t b271_input(int64_t x){
    uint32_t lo=(uint32_t)x;
    int32_t hi=(int32_t)((uint64_t)x>>32);
    if(hi==0)return lo<=UINT32_C(0x03ffffff)?(int32_t)lo:67108863;
    if(hi==-1)return lo>=UINT32_C(0xfc000000)?(int32_t)lo:-67108864;
    return hi<0?-67108864:67108863;
}
/* Q20 accumulator: +/- 2^47 maps to +/- 2^27. Compare before
 * shifting, then reconstruct the in-range 32-bit result from its two words.
 * The original clears error at BOTH exact endpoint output values too. */
static inline int32_t b271_output(int64_t acc,int32_t *error){
    uint32_t lo=(uint32_t)acc;
    int32_t hi=(int32_t)((uint64_t)acc>>32);
    int32_t y;
    if(hi>=32768){*error=0;return 134217727;}
    if(hi< -32768){*error=0;return -134217728;}
    y=(int32_t)(((uint32_t)hi<<12)|(lo>>20));
    *error=(y==134217727||y== -134217728)?0:(int32_t)(lo&UINT32_C(0xfffff));
    return y;
}
int64_t b271_filter(b237_filter *,int64_t);
#endif
