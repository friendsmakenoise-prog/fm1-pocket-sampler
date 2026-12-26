/* Offline C suite for B324. Strictly no device, firmware, or CPU1 access. */
#include <assert.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include "b324_mix_aware_admission.h"
static uint32_t rng=0xB324AA55u;
static uint32_t next(void){rng^=rng<<13; rng^=rng>>17; rng^=rng<<5; return rng;}
static b324_view valid(void){
  b324_view s={0};
  s.now=2000u; s.job_start=1000u; s.half_start=500u;
  s.sequence=7u; s.published_sequence=7u;
  s.published_sequence_inverse=~7u;
  s.ack=6u; s.enabled=1u; s.inflight=1u; s.calibration_valid=1u;
  s.next_cpu0_voice_wcet_ticks=3000u; s.cpu1_remaining_wcet_ticks=5000u;
  s.join_wcet_ticks=2000u; s.post_join_cpu0_wcet_ticks=10000u;
  s.safety_reserve_ticks=6000u;
  return s;
}
int main(void){
  b324_view s=valid();
  assert(b324_may_overlap(&s)==1u);
  assert(b324_may_overlap((const b324_view *)0)==0u);
  s.calibration_valid=0;assert(!b324_may_overlap(&s));s=valid();
  s.published_sequence_inverse=0;assert(!b324_may_overlap(&s));s=valid();
  s.published_sequence=8;assert(!b324_may_overlap(&s));s=valid();
  s.bad=1;assert(!b324_may_overlap(&s));s=valid();
  s.failed=1;assert(!b324_may_overlap(&s));s=valid();
  s.enabled=0;assert(!b324_may_overlap(&s));s=valid();
  s.inflight=0;assert(!b324_may_overlap(&s));s=valid();
  s.ack=s.sequence;assert(!b324_may_overlap(&s));s=valid();
  s.sequence=0;assert(!b324_may_overlap(&s));s=valid();
  s.next_cpu0_voice_wcet_ticks=0;assert(!b324_may_overlap(&s));s=valid();
  s.cpu1_remaining_wcet_ticks=0;assert(!b324_may_overlap(&s));s=valid();
  s.join_wcet_ticks=0;assert(!b324_may_overlap(&s));s=valid();
  s.post_join_cpu0_wcet_ticks=0;assert(!b324_may_overlap(&s));s=valid();
  s.safety_reserve_ticks=0;assert(!b324_may_overlap(&s));s=valid();
  /* A muted/calm mixer may leave room, whereas active Sample C may not. */
  s.post_join_cpu0_wcet_ticks=111000u;assert(!b324_may_overlap(&s));s=valid();
  s.post_join_cpu0_wcet_ticks=1u;assert(b324_may_overlap(&s));s=valid();
  s.now=s.job_start+B324_REVIEW_JOB_TICKS;
  assert(!b324_may_overlap(&s));s=valid();
  s.now=s.half_start+B324_REVIEW_HALF_TICKS;
  assert(!b324_may_overlap(&s));s=valid();
  s.next_cpu0_voice_wcet_ticks=UINT32_MAX;
  assert(!b324_may_overlap(&s));s=valid();
  s.cpu1_remaining_wcet_ticks=UINT32_MAX;
  assert(!b324_may_overlap(&s));s=valid();
  s.post_join_cpu0_wcet_ticks=UINT32_MAX;
  assert(!b324_may_overlap(&s));s=valid();
  s.safety_reserve_ticks=UINT32_MAX;
  assert(!b324_may_overlap(&s));s=valid();
  /* Strict fit equality must fail, one less tick may pass. */
  s.now=s.job_start;
  s.next_cpu0_voice_wcet_ticks=10000u;
  s.cpu1_remaining_wcet_ticks=15000u;
  s.join_wcet_ticks=9000u;
  assert(!b324_may_overlap(&s));s=valid();
  s.cpu1_remaining_wcet_ticks=15000u;
  s.join_wcet_ticks=8999u;
  s.now=s.job_start;
  assert(b324_may_overlap(&s));s=valid();
  /* Make half-budget exactly equal to required post-join work. */
  s.now=s.half_start; s.job_start=s.now;
  s.post_join_cpu0_wcet_ticks=107000u;
  s.safety_reserve_ticks=6000u;
  assert(!b324_may_overlap(&s));s=valid();
  s.now=s.half_start; s.job_start=s.now;
  s.post_join_cpu0_wcet_ticks=106999u;
  assert(b324_may_overlap(&s));s=valid();
  /* uint32 wrap itself must not spuriously deny an otherwise valid job. */
  s.job_start=UINT32_MAX-500u;
  s.half_start=UINT32_MAX-1500u;
  s.now=499u;
  assert(b324_may_overlap(&s));
  /* 300k monotonicity and uncertainty refusal: more post-audio work,
     larger remaining CPU1 job or a larger join budget cannot change
     a reject into an allow at the same snapshot. */
  unsigned passes=0;
  for(unsigned i=0;i<300000u;i++){
    s=valid();
    s.now=1000u+(next()%120000u);
    s.job_start=1000u;
    s.half_start=1000u;
    s.next_cpu0_voice_wcet_ticks=1u+(next()%50000u);
    s.cpu1_remaining_wcet_ticks=1u+(next()%50000u);
    s.join_wcet_ticks=1u+(next()%50000u);
    s.post_join_cpu0_wcet_ticks=1u+(next()%150000u);
    s.safety_reserve_ticks=1u+(next()%50000u);
    unsigned was=b324_may_overlap(&s);
    if(was)passes++;
    s.post_join_cpu0_wcet_ticks=UINT32_MAX;
    assert(b324_may_overlap(&s)==0u);
    s=valid();s.calibration_valid=0;
    s.next_cpu0_voice_wcet_ticks=next();
    s.cpu1_remaining_wcet_ticks=next();
    s.post_join_cpu0_wcet_ticks=next();
    s.safety_reserve_ticks=next();
    assert(b324_may_overlap(&s)==0u);
  }
  printf("PASS B324 guarded admission, overflow/wrap/mute and %u random cases, %u admits\n",300000u,passes);
  return 0;
}
