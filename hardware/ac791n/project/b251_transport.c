/* SPDX-License-Identifier: GPL-3.0-only
 * B251 native link review, NOT FOR FLASH. No production caller of start_review.
 * Register lifecycle derived from B229/B247 (SLOOP, X0X, Melodee; see B229).
 * CPU0 only owns live voice state; core1 only owns detached jobs.
 */
#include "b250_render.h"
#include "b247_protocol.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define C1_CON R(0x1EEE004u)
#define DBG_WR R(0x1EEE240u)
#define TIMER R(0x10804u)
#define MARK 0x43314d4bu
#define NONCE 0xB251A101u
#define JOB_TICKS 24000u /* provisional 1 ms ceiling, not a measured deadline */
#define HALF_TICKS 120000u /* provisional 5 ms cumulative render cutoff */
extern int b228_hold(void);
extern void b228_entry(void);
extern uint32_t b228_stack[],b228_stack_top[];
extern b247_mb_t b228_mb;
extern b250_batch b251_batch;
#define M b228_mb
static b250_link link;
static uint32_t enabled,attempted,failed,inflight,sequence,half_start,job_start;
static uint32_t original_clock,original_entry,original_pc[4],restore_pending;
/* CPU1's ONLY call out of the SRAM wait loop. All result access finishes
 * before ACK is published back in SRAM. The call target is fixed, not
 * supplied by the mailbox. No hardware I/O in the DSP job. */
static __attribute__((noinline,used)) int b251_compute(uint32_t expected,uint32_t *result)
{
    if(b250_input(&b251_batch)!=expected)return 0;
    b250_worker(&b251_batch);
    *result=b250_output(&b251_batch);
    return 1;
}
/* No XIP instruction or table accesses while waiting/parked. Inspect
 * actual linked disassembly before considering any physical activation. */
static __attribute__((section(".ram_text.b251_idle"),noinline,noreturn,used)) void b251_idle(void)
{
    uint32_t last=0,seq,seed,result,bad=0;
    int (*volatile compute)(uint32_t,uint32_t*)=b251_compute;
    if(M.nonce!=NONCE || M.nonce_inv!=~NONCE){bad=1;goto park;}
    M.ready_inv=~NONCE;SYNC();M.ready=NONCE;SYNC();
    for(;;){
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)goto park;
        seq=M.seq;
        if(seq==last)continue;
        SYNC();seed=M.seed;
        if(seq!=last+1u || M.seq_inv!=~seq || M.seed_inv!=~seed || M.seq!=seq){bad=2;goto park;}
        if(!compute(seed,&result)){bad=4;goto park;}
        SYNC();
        if(M.stop==1u && M.stop_inv==~1u)goto park;
        if(M.seq!=seq){bad=3;goto park;}
        M.result=result;M.result_inv=~result;M.completed=seq;last=seq;
        SYNC();M.ack=seq;SYNC();
    }
park:
    M.bad=bad;M.retired_inv=~B247_RETIRED;SYNC();M.retired=B247_RETIRED;SYNC();
    for(;;)SYNC();
}
void __attribute__((noreturn,used,noinline)) b228_worker(void)
{
    uint32_t lo=(uint32_t)(uintptr_t)b228_stack+256u,hi=(uint32_t)(uintptr_t)b228_stack_top-1u;
    R(0x1EEF2D8u)=hi;R(0x1EEF2DCu)=lo;R(0x1EEF2E0u)=hi;R(0x1EEF2E4u)=lo;
    R(0x1EEF2D0u)=(R(0x1EEF2D0u)&~((1u<<2)|(0x1Fu<<16)))|(1u<<3);SYNC();
    void (*volatile idle)(void)=b251_idle;
    idle();
    for(;;)SYNC();
}
static void restore(void)
{
    if(!restore_pending)return;
    uint32_t locked=!(DBG_WR&1u);
    R(0x10008u)=original_clock;R(0x01C7FFF8u)=original_entry;
    if(locked)DBG_WR=0xe7u;
    for(unsigned i=0;i<4;i++)R(0x1EEE380u+4u*i)=original_pc[i];
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;
    SYNC();restore_pending=0;
}
/* Requires both cooperative park AND hold register acknowledgement.
 * A physical hold still needs independent observation; not proven by emu. */
int b251_quiet(void)
{
    if(failed)return 0;
    if(!enabled && !restore_pending)return 1;
    enabled=0;
    M.stop_inv=~1u;SYNC();M.stop=1u;SYNC();
    uint32_t t=TIMER,i;
    for(i=0;i<100000u && (uint32_t)(TIMER-t)<6000u;i++){
        SYNC();if(M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED)break;
    }
    SYNC();
    unsigned parked=M.retired==B247_RETIRED && M.retired_inv==~B247_RETIRED;
    unsigned held=b228_hold();
    if(held)restore();
    if(!parked || !held){failed=1;return 0;}
    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK){failed=1;return 0;}
    inflight=0;return 1;
}
static int retire(void *unused){(void)unused;return b251_quiet();}
static int submit(void *unused,uint32_t digest)
{
    (void)unused;
    if(failed || inflight)return B250_FATAL;
    if(!enabled || (uint32_t)(TIMER-half_start)>=HALF_TICKS)return 0;
    if(M.bad || M.seq!=sequence || M.ack!=sequence || sequence==0xffffffffu)
        return b251_quiet()?0:B250_FATAL;
    sequence++;job_start=TIMER;inflight=1;
    M.seed=digest;M.seed_inv=~digest;M.seq_inv=~sequence;SYNC();M.seq=sequence;SYNC();
    return 1;
}
static int join(void *unused,uint32_t *digest)
{
    (void)unused;
    if(!inflight || failed)return B250_FATAL;
    for(unsigned i=0;i<200000u && (uint32_t)(TIMER-job_start)<JOB_TICKS &&
            (uint32_t)(TIMER-half_start)<HALF_TICKS;i++){
        SYNC();
        if(M.bad)break;
        if(M.ack==sequence){
            SYNC();
            uint32_t h=M.result;
            if(M.completed!=sequence || M.result_inv!=~h || M.ack!=sequence)break;
            *digest=h;inflight=0;return B250_DONE;
        }
    }
    return b251_quiet()?B250_QUIESCENT:B250_FATAL;
}
void b251_begin_half(uint32_t t){half_start=t;}
extern void b250_audio_fault(void) __attribute__((noreturn));
b250_link *b250_get_link(void){
    if(failed || inflight)b250_audio_fault();
    return enabled?&link:0;
}
/* Review-only retained symbol, deliberately NO caller in normal app.
 * Not a runtime switch, UI command, or USB command. Do not package this
 * link as firmware. Later emulator can test a separate entry build. */
int __attribute__((noinline,used)) b251_start_review(void)
{
    if(attempted || failed || enabled)return 0;
    attempted=1;
    if(!b228_hold() || R(0x1EEE348u)){failed=1;return 0;}
    volatile uint32_t *m=(volatile uint32_t*)&M;
    for(unsigned i=0;i<32;i++)m[i]=0;
    for(unsigned i=0;i<768;i++)b228_stack[i]=MARK;
    M.nonce=NONCE;M.nonce_inv=~NONCE;M.seq_inv=~0u;M.stop_inv=~0u;SYNC();
    for(unsigned i=0;i<32;i++)R(0x1EEF300u+4u*i)=0;
    unsigned locked=!(DBG_WR&1u);
    if(locked)DBG_WR=0xe7u;
    for(unsigned i=0;i<4;i++)original_pc[i]=R(0x1EEE380u+4u*i);
    R(0x1EEE384u)=0;R(0x1EEE380u)=0xffffffffu;R(0x1EEE38cu)=0;R(0x1EEE388u)=0xffffffffu;
    if(locked&&(DBG_WR&1u))DBG_WR=0xe7u;SYNC();
    original_entry=R(0x01C7FFF8u);R(0x01C7FFF8u)=(uint32_t)(uintptr_t)&b228_entry;
    original_clock=R(0x10008u);restore_pending=1;
    R(0x10008u)=original_clock|8u;SYNC();C1_CON|=8u;C1_CON&=~2u;SYNC();
    uint32_t t=TIMER;
    for(unsigned i=0;i<2000000u && (uint32_t)(TIMER-t)<480000u;i++){
        SYNC();if(M.bad || M.ready==NONCE)break;
    }
    if(M.ready!=NONCE || M.ready_inv!=~NONCE || M.bad){(void)b251_quiet();return 0;}
    R(0x10008u)=original_clock;SYNC();
    sequence=inflight=0;
    link.ctx=0;link.batch=&b251_batch;link.submit=submit;link.join=join;link.retire=retire;
    enabled=1;return 1;
}
