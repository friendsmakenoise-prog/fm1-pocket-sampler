/* SPDX-License-Identifier: GPL-3.0-only
 * B247 standalone EMULATOR ONLY. Never link into a physical firmware.
 * Start/guard ordering adapted from B233 and SLOOP (GPL-3.0).
 * No physical gate, P33, flash, USB, audio or normal app.
 */
#include "b247_protocol.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define C1_CON R(0x1EEE004u)
#define DBG_WR R(0x1EEE240u)
#define MARK 0x43314d4bu
extern int b228_hold(void);
extern void b228_entry(void);
extern uint32_t b228_stack[],b228_stack_top[];
extern b247_mb_t b228_mb;
#define M b228_mb
volatile uint32_t b247_report[32] __attribute__((section(".bss.b247_report"),aligned(64)));
volatile uint32_t b247_payload[B247_WORDS] __attribute__((section(".bss.b247_payload"),aligned(64)));
static __attribute__((noreturn,noinline)) void park(unsigned bad)
{
    M.bad=bad;
    M.retired_inv=~B247_RETIRED;SYNC();M.retired=B247_RETIRED;SYNC();
    for(;;)SYNC(); /* cooperative no-memory idle; emulator ignores HW hold */
}
void __attribute__((noreturn,used,noinline)) b228_worker(void)
{
    uint32_t lo=(uint32_t)(uintptr_t)b228_stack+256u,hi=(uint32_t)(uintptr_t)b228_stack_top-1u;
    uint32_t last=0,nonce=M.nonce,seq,seed,a;
    R(0x1EEF2D8u)=hi;R(0x1EEF2DCu)=lo;R(0x1EEF2E0u)=hi;R(0x1EEF2E4u)=lo;
    R(0x1EEF2D0u)=(R(0x1EEF2D0u)&~((1u<<2)|(0x1Fu<<16)))|(1u<<3);SYNC();
    if(nonce!=B247_NONCE || M.nonce_inv!=~nonce)park(1);
    M.ready_inv=~nonce;SYNC();M.ready=nonce;SYNC();
    for(;;){
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)park(0);
        seq=M.seq;
        if(seq==last)continue;
        SYNC();seed=M.seed;
        if(!b247_request_valid(last,seq,M.seq_inv,seed,M.seed_inv)||M.seq!=seq)park(2);
        a=seed;
        for(unsigned i=0;i<B247_WORDS;i++)a=b247_fold(a,b247_payload[i]);
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)park(0);
        if(M.seq!=seq)park(3);
        M.result=a;M.result_inv=~a;M.completed=seq;last=seq;
        SYNC();M.ack=seq;SYNC();
    }
}
/* Wait bounded by iterations AND the oscillator timer. */
static inline int within(uint32_t t,unsigned i){return i<2000000u && (uint32_t)(R(0x10804u)-t)<480000u;}
void __attribute__((noreturn,used,noinline)) fm1_cstart(void)
{
    uint32_t clk=0,entry=0,pc[4],locked=0,t,seq,seed,expected,i,reason=7,armed=0;
    volatile uint32_t *m=(volatile uint32_t *)&M;
    for(i=0;i<32u;i++)b247_report[i]=0;
    if(!b228_hold() || R(0x1EEE348u))goto finish;
    for(i=0;i<32u;i++)m[i]=0;
    for(i=0;i<768u;i++)b228_stack[i]=MARK;
    if((R(0x10800u)&15u)!=9u){R(0x10800u)=0;R(0x10808u)=0xffffffffu;R(0x10804u)=0;R(0x10800u)=0x4009u;}
    M.nonce=B247_NONCE;M.nonce_inv=~B247_NONCE;M.seq_inv=~0u;M.stop_inv=~0u;SYNC();
    for(i=0;i<32u;i++)R(0x1EEF300u+4u*i)=0;
    locked=!(DBG_WR&1u);if(locked)DBG_WR=0xe7u;
    for(i=0;i<4u;i++)pc[i]=R(0x1EEE380u+4u*i);
    R(0x1EEE384u)=0;R(0x1EEE380u)=0xffffffffu;R(0x1EEE38cu)=0;R(0x1EEE388u)=0xffffffffu;
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;SYNC();
    entry=R(0x01C7FFF8u);R(0x01C7FFF8u)=(uint32_t)(uintptr_t)&b228_entry;
    clk=R(0x10008u);R(0x10008u)=clk|8u;SYNC();C1_CON|=8u;C1_CON&=~2u;SYNC();armed=1;
    t=R(0x10804u);
    for(i=0;within(t,i);i++){SYNC();if(M.bad || M.ready==B247_NONCE)break;}
    b247_report[5]=M.ready;
    if(M.ready!=B247_NONCE || M.ready_inv!=~B247_NONCE || M.bad){reason=8;goto retire;}
    R(0x10008u)=clk;SYNC();
    /* 128 valid jobs, then a deterministic one-bit payload error.
     * Core0 never accepts a result without comparing to a fresh reference.
     * Production FM validation is a different problem; no timing claim. */
    for(seq=1;seq<=B247_JOBS+1u;seq++){
        seed=seq*0x9e3779b1u;expected=b247_expected(seed);
        for(i=0;i<B247_WORDS;i++)b247_payload[i]=b247_word(seed,i);
        if(seq==B247_JOBS+1u)b247_payload[17]^=0x00200000u;
        M.seed=seed;M.seed_inv=~seed;M.seq_inv=~seq;SYNC();M.seq=seq;SYNC();
        b247_report[3]=seq;t=R(0x10804u);
        for(i=0;within(t,i);i++){SYNC();if(M.bad || M.ack==seq)break;}
        if(M.bad){reason=2;break;}
        if(M.ack!=seq){reason=4;break;}
        if(!b247_result_valid(seq,M.ack,M.result,M.result_inv,expected)){reason=3;break;}
        if(seq>B247_JOBS){reason=9;break;}
        b247_report[2]=seq;
    }
retire:
    M.stop_inv=~1u;SYNC();M.stop=1u;SYNC();t=R(0x10804u);
    for(i=0;within(t,i);i++){SYNC();if(M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED)break;}
    b247_report[6]=(M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED);
    b247_report[7]=M.ack;b247_report[8]=M.bad;b247_report[9]=M.completed;
    b247_report[10]=b228_hold(); /* register acknowledgement, NOT emulator scheduling proof */
    b247_report[11]=C1_CON;
    SYNC();R(0x10008u)=clk;R(0x01C7FFF8u)=entry;
    if(locked)DBG_WR=0xe7u;
    for(i=0;i<4u;i++)R(0x1EEE380u+4u*i)=pc[i];
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;
    SYNC();
    b247_report[12]=1;
    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK)b247_report[12]=0;
finish:
    b247_report[1]=reason;b247_report[4]=armed;SYNC();
    b247_report[0]=B247_FINISHED;SYNC();
    for(;;)SYNC();
}
