/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef B231_GATE_H
#define B231_GATE_H
#include <stdint.h>
/* 0 = eligible; 7 = reset read failed; 8 = reset flags; 9 = key gate. */
static inline unsigned b231_gate(uint32_t errors,uint32_t p3,uint32_t rst,uint32_t seen,uint32_t total,unsigned held)
{
    if(errors)return 7u;
    if(!(p3&1u)||(p3&0x7cu)||(rst&0x20u))return 8u;
    if(!total||total>4096u||seen>total||seen*4u<=total*3u||!held)return 9u;
    return 0u;
}
#endif
