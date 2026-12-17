#ifndef B269_PROFILE_H
#define B269_PROFILE_H
#include <stdint.h>
/* CPU0 only. 1 of 67 kernel invocations, across 64 complete audio halves.
 * Timer frequency is the existing 24 MHz audio timing source. */
enum { B269_PERIOD=67, B269_WINDOW=64, B269_MAX_TICKS=139320, B269_MAX_SAMPLES=1468 };
typedef struct {
    uint32_t halves,skip,ticks,samples,bad,shown_ticks,shown_samples,shown_bad;
} b269_profile;
_Static_assert(sizeof(b269_profile)==32,"profile size");
static inline void b269_reset(b269_profile *p){
    p->halves=p->skip=p->ticks=p->samples=p->bad=0;
    p->shown_ticks=p->shown_samples=p->shown_bad=0;
}
static inline void b269_next_half(b269_profile *p){
    if(p->halves==B269_WINDOW){
        p->shown_ticks=p->ticks;p->shown_samples=p->samples;p->shown_bad=p->bad;
        p->ticks=p->samples=p->bad=0;p->halves=0;
    }
    ++p->halves;
}
static inline unsigned b269_sample_due(b269_profile *p){
    if(p->skip){--p->skip;return 0;}
    p->skip=B269_PERIOD-1;return 1;
}
static inline void b269_record(b269_profile *p,uint32_t elapsed){
    /* Reject implausible or excessive counts rather than overflow sums. */
    if(elapsed>B269_MAX_TICKS || p->samples>=B269_MAX_SAMPLES){p->bad=1;return;}
    p->ticks+=elapsed;++p->samples;
}
static inline uint32_t b269_average_us(const b269_profile *p){
    /* Approximate contribution per half, including measurement overhead.
     * Divide first to keep all intermediate values in uint32_t. */
    return ((p->shown_ticks/B269_WINDOW)*B269_PERIOD)/24u;
}
#endif
