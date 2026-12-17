#ifndef B263_GATE_H
#define B263_GATE_H
#include <stdint.h>
#define B261_ARM 0xB261A10Du
static inline void b261_clear(volatile uint32_t *p){for(unsigned i=0;i<4;i++)p[i]=0;}
static inline void b261_arm(volatile uint32_t *p,uint32_t power){p[2]=power;p[3]=~power;p[1]=~B261_ARM;p[0]=B261_ARM;}
/* Return 0 default, 1 valid one-shot, -1 torn/invalid; always consume. */
static inline int b261_take(volatile uint32_t *p,uint32_t *power){
    uint32_t a=p[0],b=p[1],c=p[2],d=p[3];b261_clear(p);
    if(!(a|b|c|d))return 0;
    if(a!=B261_ARM||b!=~B261_ARM||d!=~c)return -1;
    *power=c;return 1;
}
/* SEL (bit 3) held, fresh OCT+ (bit 1) edge, no other keys.
 * Never launch when unarmed or previously attempted/failed/active. */
static inline int b263_combo(unsigned arm,unsigned used,uint32_t notes,uint32_t buttons,uint32_t pressed){
    return arm&&!used&&!notes&&buttons==10u&&(pressed&2u)!=0;
}
#endif
