/* B324 - conservative, read-only CPU0/CPU1 overlap planning.
 * SOURCE REVIEW ONLY. Not connected to a device or firmware.
 * Keeps the B313/B312 20-byte transport and 64-byte CPU1 mailbox untouched.
 * Never enable adaptive voices without calibrated device WCETs and real
 * post-join audio costs (other FM voices, A/B/C, filter, delay and DMA).
 * The 24,000 / 120,000 TIMER bounds are inherited PROVISIONAL B313 values.
 * The boolean calibration_valid must be zero in all uncalibrated firmware.
 */
#ifndef B324_MIX_AWARE_ADMISSION_H
#define B324_MIX_AWARE_ADMISSION_H
#include <stdint.h>
#define B324_REVIEW_JOB_TICKS 24000u
#define B324_REVIEW_HALF_TICKS 120000u
typedef struct {
  uint32_t now, job_start, half_start;
  uint32_t sequence, published_sequence, published_sequence_inverse, ack, bad;
  uint32_t enabled, failed, inflight;
  uint32_t calibration_valid; /* UNKNOWN/0 always denies. */
  uint32_t next_cpu0_voice_wcet_ticks;
  uint32_t cpu1_remaining_wcet_ticks; /* includes current CPU1 drum job */
  uint32_t join_wcet_ticks;
  uint32_t post_join_cpu0_wcet_ticks; /* includes OTHER FM + A/B/C and FX */
  uint32_t safety_reserve_ticks; /* additional IRQ/memory contention reserve */
} b324_view;

/* Only for elapsed TIMER differences smaller than one full 32-bit wrap.
 * Use uint64 for every sum to deny instead of wrapping into a false PASS.
 * A prospective CPU0 voice and the pending CPU1 drum work overlap.
 * The end-to-end remaining budget must include their MAX, a joined/retired
 * worker, and ALL subsequent audio processing and DMA publication.
 */
static inline unsigned b324_may_overlap(const b324_view *s){
  if(!s || !s->calibration_valid || !s->enabled || s->failed ||
     !s->inflight || s->bad || !s->sequence ||
     s->published_sequence!=s->sequence ||
     s->published_sequence_inverse!=~s->sequence ||
     s->ack==s->sequence ||
     !s->next_cpu0_voice_wcet_ticks || !s->cpu1_remaining_wcet_ticks ||
     !s->join_wcet_ticks || !s->post_join_cpu0_wcet_ticks ||
     !s->safety_reserve_ticks) return 0u;
  uint32_t elapsed_job=(uint32_t)(s->now-s->job_start);
  uint32_t elapsed_half=(uint32_t)(s->now-s->half_start);
  if(elapsed_job>=B324_REVIEW_JOB_TICKS ||
     elapsed_half>=B324_REVIEW_HALF_TICKS)return 0u;
  uint32_t concurrent=(s->next_cpu0_voice_wcet_ticks>
          s->cpu1_remaining_wcet_ticks)?s->next_cpu0_voice_wcet_ticks:
          s->cpu1_remaining_wcet_ticks;
  uint64_t to_join=(uint64_t)concurrent+s->join_wcet_ticks;
  uint64_t to_finish=to_join+s->post_join_cpu0_wcet_ticks+
                     s->safety_reserve_ticks;
  /* Strict inequality excludes boundary ties (no margin). */
  if(to_join>=(uint64_t)B324_REVIEW_JOB_TICKS-elapsed_job)return 0u;
  if(to_finish>=(uint64_t)B324_REVIEW_HALF_TICKS-elapsed_half)return 0u;
  return 1u;
}
#endif
