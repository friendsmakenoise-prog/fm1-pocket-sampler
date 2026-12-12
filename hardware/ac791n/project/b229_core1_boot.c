/* SPDX-License-Identifier: GPL-3.0-only
 * Boot-only fixed-operation core1 experiment, adapted from SLOOP
 * (isod89/sloop-fm1, main tree bac9c05ea7627449405aa10e48da21d75b6c8c56),
 * fm1_cpu1.h, fm1_sys.h and fm1_guard.h.
 * Copyright (C) 2026 Charles Vestal (X0X), Andre Rezemini (sloop-lab),
 * Leo Kuroshita (SLOOP); startup research by Kerem Kilic (Melodee).
 * No runtime jobs, writes to NOR, USB, audio, clock-speed or supply changes.
 */
#include <stdint.h>
#include "b228_selftest_math.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define C1_CON R(0x1EEE004u)
#define DBG_WR R(0x1EEE240u)
#define DBG_CLR R(0x1EEE248u)
#define DBG_EN R(0x1EEE340u)
#define BUS 0x003F0030u
#define MARK 0x43314d4bu
#define DONE 0x4331444fu
extern uint32_t b228_stack[], b228_stack_top[];
extern void b228_entry(void);
typedef struct {
    volatile uint32_t seed;
    uint32_t pad0[15];
    volatile uint32_t result,inverse,done;
    uint32_t pad1[13];
} b228_mailbox_t;
_Static_assert(sizeof(b228_mailbox_t)==128u,"mailbox lines");
extern b228_mailbox_t b228_mb; /* aligned by pinned appended assembly placement */
/* No BSS access: also called before normal BSS initialization. Adapted from
 * SLOOP fm1_cpu1_halt (bus traps temporarily masked around core hold). */
int __attribute__((noinline,used)) b228_hold(void)
{
    uint32_t locked=!(DBG_WR&1u),en,bus=BUS;
    volatile uint32_t n;
    if((C1_CON&0xAu)==2u)return 1;
    __asm__("" : "+r"(bus));
    if(locked)DBG_WR=0xE7u;
    en=DBG_EN;DBG_EN=en&~bus;SYNC();
    C1_CON|=2u;C1_CON&=~8u;SYNC();
    for(n=0;n<256u;n++);
    DBG_CLR=bus;SYNC();DBG_EN=en;
    if(locked&&(DBG_WR&1u))DBG_WR=0xE7u;
    SYNC();
    return (C1_CON&0xAu)==2u;
}
/* Fixed entry; there is no function pointer, work queue or live synth state. */
void __attribute__((noreturn,used,noinline)) b228_worker(void)
{
    uint32_t lo=(uint32_t)(uintptr_t)b228_stack+256u;
    uint32_t hi=(uint32_t)(uintptr_t)b228_stack_top-1u;
    uint32_t result;
    R(0x1EEF2D8u)=hi;R(0x1EEF2DCu)=lo;
    R(0x1EEF2E0u)=hi;R(0x1EEF2E4u)=lo;
    R(0x1EEF2D0u)=(R(0x1EEF2D0u)&~((1u<<2)|(0x1Fu<<16)))|(1u<<3);
    SYNC();
    result=b228_calc(b228_mb.seed);
    b228_mb.result=result;b228_mb.inverse=~result;SYNC();b228_mb.done=DONE;SYNC();
    for(;;)SYNC(); /* XIP stays on until core0 has held us. */
}
/* Returns 1 PASS, 2 timeout, 3 invalid response/canary, 4 protection active,
 * 5 hold failure (caller must NOT proceed to normal boot).
 * Called exclusively before USB, flash accesses, DMA and Timer5. */
unsigned __attribute__((noinline,used)) b228_selftest(void)
{
    uint32_t i,locked,pc[4],entry,clk,t0,seed,result,inv,done,mark=MARK;
    if(!b228_hold())return 5u;
    /* Never override an existing CPU0 write-protection window. */
    if(R(0x1EEE348u))return 4u;
    for(i=0;i<768u;i++)b228_stack[i]=MARK;
    seed=R(0x10804u)^0xB228C101u;
    b228_mb.seed=seed;b228_mb.done=0;b228_mb.result=0;b228_mb.inverse=0;SYNC();
    for(i=0;i<32u;i++)R(0x1EEF300u+4u*i)=0;
    locked=!(DBG_WR&1u);
    if(locked)DBG_WR=0xE7u;
    for(i=0;i<4u;i++)pc[i]=R(0x1EEE380u+4u*i);
    R(0x1EEE384u)=0;R(0x1EEE380u)=0xFFFFFFFFu;
    R(0x1EEE38Cu)=0;R(0x1EEE388u)=0xFFFFFFFFu;
    if(locked&&(DBG_WR&1u))DBG_WR=0xE7u;
    SYNC();
    entry=R(0x01C7FFF8u);
    R(0x01C7FFF8u)=(uint32_t)(uintptr_t)&b228_entry;
    clk=R(0x10008u);R(0x10008u)=clk|8u;SYNC();
    C1_CON|=8u;C1_CON&=~2u;SYNC();
    t0=R(0x10804u);
    /* Timer and iteration bounds: even an unexpectedly stopped timer cannot
     * make this a forever wait. Watchdog armed by parent before the test. */
    for(i=0;i<2000000u && (uint32_t)(R(0x10804u)-t0)<480000u;i++){
        SYNC();if(b228_mb.done==DONE)break;
    }
    if(!b228_hold())return 5u; /* No normal boot or NOR activity on failure. */
    SYNC();R(0x10008u)=clk;R(0x01C7FFF8u)=entry;
    if(locked)DBG_WR=0xE7u;
    for(i=0;i<4u;i++)R(0x1EEE380u+4u*i)=pc[i];
    if(locked&&(DBG_WR&1u))DBG_WR=0xE7u;
    SYNC();
    done=b228_mb.done;result=b228_mb.result;inv=b228_mb.inverse;
    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK)mark=0;
    if(done!=DONE)return 2u;
    return b228_valid(seed,done,result,inv,mark)?1u:3u;
}
