/* B320 REVIEW-ONLY pure chop PCM mathematics.
 * Preserve signed-floor Q16 interpolation and >>9 rounding.
 * Preconditions proven from native B313 source:
 * s0,s1 in [-32768,32767] (int16 mu-law decode);
 * frac in [0,65535]; extra_gain in [0,32768];
 * v->gain_q15 in [0,131068] (bb40_gain_mul clamp).
 * Maximum unsigned gain product: 32767*131068 < 2^32;
 * maximum sample product +511: 32768*131068+511 < 2^32.
 * NO RAM globals, NO DSP features removed, NO CPU1 changes.
 */
#ifndef B320_CHOP32_H
#define B320_CHOP32_H
#include <stdint.h>
static inline int32_t b320_interp32(int32_t s0,int32_t s1,uint32_t frac){
    int32_t d=s1-s0;
    uint32_t mag=(uint32_t)(d<0?-d:d);
    uint32_t product=mag*frac;
    return s0+(d<0?-(int32_t)((product+65535u)>>16):
                    (int32_t)(product>>16));
}
static inline int32_t b320_output32(int32_t x,uint32_t gain){
    uint32_t magnitude=(uint32_t)(x<0?-x:x);
    uint32_t product=magnitude*gain;
    return x<0?-(int32_t)((product+511u)>>9):
                (int32_t)(product>>9);
}
#endif
