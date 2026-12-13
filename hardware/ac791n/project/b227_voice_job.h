/* SPDX-License-Identifier: GPL-3.0-only
 * B227: private voice job contract. No HAL, atomics or hardware startup.
 * Caller must guarantee exclusive ownership and a quiesced worker before
 * inspecting results, committing or reusing the job. Transport is separate.
 */
#ifndef B227_VOICE_JOB_H
#define B227_VOICE_JOB_H
#include <stdint.h>
#include "bboy_msfa_core.h"
typedef struct {
    bb_msfa_voice_t voice;
    bb_msfa_scratch_t scratch;
    int32_t out[BB_MSFA_N];
} b227_voice_job_t;
static inline void b227_prepare(b227_voice_job_t *j,const bb_msfa_voice_t *live)
{
    j->voice=*live;
}
static inline void b227_compute(b227_voice_job_t *j)
{
    bb_msfa_voice_compute_private(&j->voice,j->out,&j->scratch);
}
/* Only after a validated completion and confirmed worker quiescence. */
static inline void b227_commit(const b227_voice_job_t *j,bb_msfa_voice_t *live,int32_t out[BB_MSFA_N])
{
    unsigned i;
    *live=j->voice;
    for(i=0;i<BB_MSFA_N;i++)out[i]=j->out[i];
}
/* If the worker did not finish, it must be stopped before this is called.
 * The live voice was never touched by the worker, so recompute exactly once. */
static inline void b227_fallback(bb_msfa_voice_t *live,int32_t out[BB_MSFA_N])
{
    bb_msfa_voice_compute(live,out);
}
#endif
