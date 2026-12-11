/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef B228_SELFTEST_MATH_H
#define B228_SELFTEST_MATH_H
#include <stdint.h>
static inline uint32_t b228_calc(uint32_t x){for(unsigned i=0;i<64u;i++)x=x*1664525u+1013904223u;return x;}
static inline int b228_valid(uint32_t seed,uint32_t done,uint32_t result,uint32_t inverse,uint32_t mark){return done==0x4331444fu && mark==0x43314d4bu && result==b228_calc(seed) && inverse==~result;}
#endif
