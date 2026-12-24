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
/* B317 only: exact raw TIMER ticks in five BASE-16 characters.
 * Hex digits fit the existing five-glyph slot while avoiding a large
 * decimal-division/subtraction routine in the AUTO display overlay.
 * C0HX expressly signals HEX: values 00000..FFFFF are exact unscaled ticks.
 * OVER! is >1048575; ----- means no CPU0 first-voice timing observed.
 * Returns read-only literal sentinel or caller-owned six-byte buffer.
 * Does not touch CPU1, IRQ, audio sample, mixer, NOR or firmware identity.
 */
static inline const char *b317_footer_hex5(char out[6],
                                           uint32_t peak,unsigned valid){
    if(!valid)return "-----";
    if(peak>0xfffffu)return "OVER!";
    for(unsigned i=0;i<5u;i++){
        unsigned nib=(peak>>(16u-4u*i))&15u;
        out[i]=(char)(nib+(nib<10u?'0':('A'-10)));
    }
    out[5]=0;
    return out;
}
#endif
