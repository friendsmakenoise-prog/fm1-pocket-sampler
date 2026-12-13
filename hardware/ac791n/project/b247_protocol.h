/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef B247_PROTOCOL_H
#define B247_PROTOCOL_H
#include <stdint.h>
#define B247_WORDS 64u
#define B247_JOBS 128u
#define B247_NONCE 0xB247A101u
#define B247_RETIRED 0xB247DEADu
#define B247_FINISHED 0xB247D00Du
/* Separate 64-byte lines, single writer per line. No pointers or dispatch. */
typedef struct {
    volatile uint32_t seq,seq_inv,seed,seed_inv,nonce,nonce_inv,stop,stop_inv;
    uint32_t pad0[8];
    volatile uint32_t ready,ready_inv,ack,result,result_inv,bad,retired,retired_inv,completed;
    uint32_t pad1[7];
} b247_mb_t;
_Static_assert(sizeof(b247_mb_t)==128,"mailbox geometry");
static inline uint32_t b247_word(uint32_t seed,unsigned i){return (seed^((i+1u)*0x9e3779b1u))*1664525u+1013904223u;}
static inline uint32_t b247_fold(uint32_t a,uint32_t w){return (a^w)*1664525u+1013904223u;}
static inline uint32_t b247_expected(uint32_t seed){uint32_t a=seed;for(unsigned i=0;i<B247_WORDS;i++)a=b247_fold(a,b247_word(seed,i));return a;}
static inline int b247_request_valid(uint32_t last,uint32_t seq,uint32_t seq_inv,uint32_t seed,uint32_t seed_inv){return seq==last+1u && seq_inv==~seq && seed_inv==~seed;}
static inline int b247_result_valid(uint32_t seq,uint32_t ack,uint32_t result,uint32_t inverse,uint32_t expected){return ack==seq && inverse==~result && result==expected;}
#endif
