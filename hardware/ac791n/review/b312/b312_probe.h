/* SPDX-License-Identifier: GPL-3.0-only
 * B312 ABI-safe CPU0/CPU1 readiness decision. REVIEW ONLY, NO FWSC.
 *
 * This pure function DOES NOT read hardware registers, accept/consume ACK,
 * touch the shared worker, or change the existing b250_link structure.
 * The snapshot must eventually be captured from the *same* rebuilt native
 * transport module with a real csync and a calibrated worst-case voice time.
 * An unset voice bound (0) always rejects the extra voice.
 */
#ifndef B312_PROBE_H
#define B312_PROBE_H
#include <stdint.h>
#define B312_JOB_TICKS 24000u
#define B312_HALF_TICKS 120000u
typedef struct {
    uint32_t now;
    uint32_t job_start;
    uint32_t half_start;
    uint32_t sequence;
    uint32_t published_sequence;
    uint32_t published_sequence_inverse;
    uint32_t ack;
    uint32_t bad;
    uint32_t enabled;
    uint32_t failed;
    uint32_t inflight;
    uint32_t next_voice_wcet_ticks;
    uint32_t join_reserve_ticks;
} b312_probe_view;
static inline unsigned b312_probe_can_add_voice(const b312_probe_view *s){
    if(!s || !s->enabled || s->failed || !s->inflight || s->bad ||
       !s->sequence || s->published_sequence!=s->sequence ||
       s->published_sequence_inverse!=~s->sequence ||
       s->ack==s->sequence ||
       !s->next_voice_wcet_ticks || !s->join_reserve_ticks)return 0u;
    /* Wrap-safe only for elapsed times within one 32-bit timer cycle.
     * Never interpret these numbers as emulator global instruction steps. */
    uint32_t elapsed_job=(uint32_t)(s->now-s->job_start);
    uint32_t elapsed_half=(uint32_t)(s->now-s->half_start);
    if(elapsed_job>=B312_JOB_TICKS || elapsed_half>=B312_HALF_TICKS)return 0u;
    uint32_t cost=s->next_voice_wcet_ticks+s->join_reserve_ticks;
    if(cost<s->next_voice_wcet_ticks)return 0u;
    if(cost>=B312_JOB_TICKS-elapsed_job ||
       cost>=B312_HALF_TICKS-elapsed_half)return 0u;
    return 1u;
}
#endif
