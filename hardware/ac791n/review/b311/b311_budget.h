/* SPDX-License-Identifier: GPL-3.0-only
 * B311 review-only budget gate. NOT calibrated / do not flash.
 * A complete CPU1 ACK is checked only by the existing join() path.
 */
#ifndef B311_BUDGET_H
#define B311_BUDGET_H
#include <stdint.h>
#define B311_WORKER_TICKS 24000u
#define B311_HALF_TICKS 120000u
typedef struct {
    uint32_t job_elapsed_ticks;
    uint32_t half_elapsed_ticks;
    uint32_t next_voice_wcet_ticks;
    uint32_t join_reserve_ticks;
    uint32_t cpu1_pending;
    uint32_t invalid_mailbox;
} b311_budget_view;
static inline unsigned b311_can_render_extra(const b311_budget_view *v){
    if(!v || !v->cpu1_pending || v->invalid_mailbox ||
       !v->next_voice_wcet_ticks || !v->join_reserve_ticks)return 0u;
    if(v->job_elapsed_ticks>=B311_WORKER_TICKS ||
       v->half_elapsed_ticks>=B311_HALF_TICKS)return 0u;
    uint32_t cost=v->next_voice_wcet_ticks+v->join_reserve_ticks;
    if(cost<v->next_voice_wcet_ticks)return 0u;
    if(cost>=B311_WORKER_TICKS-v->job_elapsed_ticks ||
       cost>=B311_HALF_TICKS-v->half_elapsed_ticks)return 0u;
    return 1u;
}
#endif
