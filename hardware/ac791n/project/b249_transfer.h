/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef B249_TRANSFER_H
#define B249_TRANSFER_H
#include <stdint.h>
/* All caller buffers must be 4-byte aligned and lengths divisible by four.
 * Alias attribute permits representation access without violating C aliasing. */
typedef uint32_t b249_word_t __attribute__((__may_alias__));
static inline uint32_t b249_word_hash(uint32_t h,const void *buf,unsigned n){
    const b249_word_t *s=buf;
    for(unsigned i=0;i<n/4u;i++)h=(h^s[i])*16777619u;
    return h;
}
static inline void b249_word_copy(void *dst,const void *src,unsigned n){
    b249_word_t *d=dst;const b249_word_t *s=src;
    for(unsigned i=0;i<n/4u;i++)d[i]=s[i];
}
#endif
