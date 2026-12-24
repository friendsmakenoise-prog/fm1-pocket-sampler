/* SPDX-License-Identifier: GPL-3.0-only
 * B314 review-only CPU0 timing footer, PURE formatting and refresh policy.
 * No CPU1 mailbox access, IRQ manipulation or new audio processing.
 */
#ifndef B314_TELEMETRY_H
#define B314_TELEMETRY_H
#include <stdint.h>
#define B314_PHASE_BITS 20u
#define B314_PHASE_MASK 4095u
#define B314_REFRESH_PHASES 24u
#define B314_STATE_MASK 7u
/* A 32-bit 0x10804 TIMER tick is approximately 1/24 million second in
 * prior guards. 24 * 2^20 ticks makes a ~1.05s low-priority redraw cadence.
 * Modulo-4096 phase arithmetic survives TIMER wrap-around. */
static inline uint32_t b314_footer_stamp(uint32_t state_plus_one,uint32_t now){
    return (((now>>B314_PHASE_BITS)&B314_PHASE_MASK)<<3)|
           (state_plus_one&B314_STATE_MASK);
}
static inline unsigned b314_footer_due(uint32_t displayed,uint32_t state_plus_one,
                                       uint32_t now,uint32_t voice_count){
    if((displayed&B314_STATE_MASK)!=(state_plus_one&B314_STATE_MASK))return 1u;
    if(!voice_count)return 0u;
    uint32_t phase=(now>>B314_PHASE_BITS)&B314_PHASE_MASK;
    uint32_t previous=(displayed>>3)&B314_PHASE_MASK;
    return (((phase-previous)&B314_PHASE_MASK)>=B314_REFRESH_PHASES)?1u:0u;
}
static inline void b314_footer_decimal5(char out[6],uint32_t peak,unsigned valid){
    if(!valid){out[0]='-';out[1]='-';out[2]='-';out[3]='-';out[4]='-';out[5]=0;return;}
    if(peak>99999u){out[0]='O';out[1]='V';out[2]='E';out[3]='R';out[4]='!';out[5]=0;return;}
    /* B316 size experiment: 17-bit, five-digit BCD double dabble.
     * No table, divide or 64-bit operation; bounded display-only loop.
     * Exhaustive 100,000-value host regression is mandatory.
     */
    uint32_t bcd=0u;
    for(unsigned bit=0u;bit<17u;bit++){
        for(unsigned shift=0u;shift<20u;shift+=4u){
            if(((bcd>>shift)&15u)>4u)bcd+=3u<<shift;
        }
        bcd=(bcd<<1u)|((peak>>(16u-bit))&1u);
    }
    for(unsigned i=0u;i<5u;i++)
        out[i]=(char)('0'+((bcd>>(16u-4u*i))&15u));
    out[5]=0;
}
#endif
