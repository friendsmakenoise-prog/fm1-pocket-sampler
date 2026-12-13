/* SPDX-License-Identifier: GPL-3.0-only
 * FM846 render integration; no CPU1 startup or device access in this module.
 * Core0 owns live voices. Only the detached batch is shared. */
#ifndef B250_RENDER_H
#define B250_RENDER_H
#include "bboy_msfa_core.h"
#include <stdint.h>
#include <stddef.h>
typedef uint32_t b250_word __attribute__((__may_alias__));
typedef struct { bb_msfa_voice_t voice[3]; int32_t out[3][64]; bb_msfa_scratch_t scratch; } b250_batch;
_Static_assert(sizeof(bb_msfa_voice_t)==472 && sizeof(b250_batch)==2696,"FM846 ABI");
_Static_assert(_Alignof(bb_msfa_voice_t)>=4 && offsetof(b250_batch,out)%4==0,"word alignment");
static inline void b250_copy(void *dst,const void *src,unsigned bytes){b250_word *d=dst;const b250_word *s=src;for(unsigned i=0;i<bytes/4;i++)d[i]=s[i];}
static inline uint32_t b250_hash(uint32_t h,const void *src,unsigned bytes){const b250_word *s=src;for(unsigned i=0;i<bytes/4;i++)h=(h^s[i])*16777619u;return h;}
static inline uint32_t b250_input(const b250_batch *b){return b250_hash(2166136261u,b->voice,sizeof b->voice);}
static inline uint32_t b250_output(const b250_batch *b){return b250_hash(b250_input(b),b->out,sizeof b->out);}
static inline void b250_voice(bb_msfa_voice_t *v,int32_t *o){if(bb_msfa_voice_active(v))bb_msfa_voice_compute(v,o);else for(unsigned j=0;j<64;j++)o[j]=0;}
static inline void b250_worker(b250_batch *b){for(unsigned i=0;i<3;i++){if(bb_msfa_voice_active(&b->voice[i]))bb_msfa_voice_compute_private(&b->voice[i],b->out[i],&b->scratch);else for(unsigned j=0;j<64;j++)b->out[i][j]=0;}}
/* A transport may not return QUIESCENT until it has established the worker
 * cannot access the batch again. FATAL requires the enclosing firmware to
 * stop audio and enter its fault/recovery path, not continue normal mixing. */
enum { B250_FATAL=-1, B250_QUIESCENT=0, B250_DONE=1 };
typedef struct { void *ctx; b250_batch *batch;
 int (*submit)(void *,uint32_t); int (*join)(void *,uint32_t *);
 int (*retire)(void *); } b250_link;
/* Submit returns 0 only if no job was published. Join returns DONE only when
 * the worker has finished all batch access; digest mismatch retires it before
 * recomputation. A fatal return must never be used as a rendered block. */
static inline int b250_render(b250_link *link,bb_msfa_voice_t *v[7],int32_t *o[7]){
    int sent=0;
    if(link){
        b250_batch *b=link->batch;
        for(unsigned i=0;i<3;i++)b250_copy(&b->voice[i],v[i+3],sizeof b->voice[i]);
        sent=link->submit(link->ctx,b250_input(b));
        if(sent<0)return B250_FATAL;
    }
    for(unsigned i=0;i<3;i++)b250_voice(v[i],o[i]);
    if(!sent){for(unsigned i=3;i<7;i++)b250_voice(v[i],o[i]);return B250_QUIESCENT;}
    b250_voice(v[6],o[6]);
    uint32_t digest=0;int status=link->join(link->ctx,&digest);
    if(status==B250_FATAL)return B250_FATAL;
    if(status==B250_DONE && digest==b250_output(link->batch)){
        for(unsigned i=0;i<3;i++){b250_copy(v[i+3],&link->batch->voice[i],sizeof *v[i+3]);b250_copy(o[i+3],link->batch->out[i],256);}
        return B250_DONE;
    }
    if(status==B250_DONE && !link->retire(link->ctx))return B250_FATAL;
    if(status!=B250_DONE && status!=B250_QUIESCENT)return B250_FATAL;
    for(unsigned i=3;i<6;i++)b250_voice(v[i],o[i]);
    return B250_QUIESCENT;
}
#endif
