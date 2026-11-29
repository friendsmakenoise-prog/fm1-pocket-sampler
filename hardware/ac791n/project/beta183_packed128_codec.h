/* SPDX-License-Identifier: GPL-3.0-only
 * B183 offline packed-128 candidate. No device service or opcode.
 * Input and output must be separate non-overlapping buffers.
 */
#ifndef B183_PACKED128_CODEC_H
#define B183_PACKED128_CODEC_H
#include <stdint.h>
#include <stddef.h>
#define B183_PACK_RAW 128u
#define B183_PACK_DATA 147u
#define B183_PACK_FRAME (15u+B183_PACK_DATA)
static inline size_t b183_pack128(const uint8_t *raw,size_t n,
                                  uint8_t *out,size_t cap){
    size_t i=0u,j=0u;
    if(!raw||!out||n!=B183_PACK_RAW||cap<B183_PACK_DATA)return 0u;
    while(i<n){
        unsigned k,count=(unsigned)(n-i);
        uint8_t mask=0u;
        if(count>7u)count=7u;
        for(k=0u;k<count;k++){
            uint8_t v=raw[i+k];
            mask|=(uint8_t)((v>>7u)<<k);
            out[j+1u+k]=(uint8_t)(v&127u);
        }
        out[j]=mask;
        i+=count;j+=1u+count;
    }
    return j;
}
#endif
