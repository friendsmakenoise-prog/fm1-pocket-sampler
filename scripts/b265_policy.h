#ifndef B265_POLICY_H
#define B265_POLICY_H
#include <stdint.h>
#define B265_READY 0x265aa551u
enum {B265_OFF=0,B265_ON=1,B265_FLASH=2,B265_AUDIO=3,B265_WORK=4,B265_POWER=5};
static inline int b265_action(unsigned ready,uint32_t notes,uint32_t buttons,uint32_t pressed,uint32_t note_edge,unsigned synth){
    return ready&&((!notes&&buttons==4096u&&(pressed&4096u))||(synth&&!buttons&&(notes&note_edge&0x07ffffffu)));
}
static inline int b265_retired_ok(unsigned held,unsigned enabled,unsigned failed,unsigned inflight,unsigned pending,uint32_t bad,uint32_t seq,uint32_t ack,uint32_t complete,uint32_t local,uint32_t retired,uint32_t inverse,uint32_t result,uint32_t result_inverse){
    return held&&!enabled&&!failed&&!inflight&&!pending&&!bad&&seq==ack&&ack==complete&&complete==local&&retired==0xb247deadu&&inverse==~0xb247deadu&&(!seq||result_inverse==~result);
}
#endif
