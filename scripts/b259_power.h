/* SPDX-License-Identifier: GPL-3.0-only
 * B259 review only. Fixed V15 analog transaction sequence, independently
 * transcribed from Melodee BUILDING.md, "The stock supply setup".
 * Reference: keremimo/melodee firmware/hal/fm1_power.h, blob
 * db4a6ce34b175e56d9707f0a69e8661009eb44e4 (GPL-3.0-only).
 * Caller supplies bounded P33 transaction, settle; IRQs off, CPU1 held.
 * No retry, speculative rollback or PLL writes.
 */
#ifndef B259_POWER_H
#define B259_POWER_H
#include <stdint.h>
typedef int (*b259_transfer)(void *,unsigned,unsigned,uint8_t,uint8_t *);
typedef void (*b259_delay)(void *);
static int b259_field(void *ctx,b259_transfer x,unsigned reg,unsigned mask,unsigned value)
{
    uint8_t old=0,unused=0;
    return x(ctx,4,reg,0x5e,&old)&&x(ctx,0,reg,(uint8_t)((old&~mask)|(value&mask)),&unused);
}
static int b259_power(void *ctx,b259_transfer x,b259_delay settle,uint8_t readings[4])
{
    uint8_t v=0;
#define FIELD(a,m,b) do {if(!b259_field(ctx,x,a,m,b))return 0;}while(0)
#define X(o,a,b) do {if(!x(ctx,o,a,b,&v))return 0;}while(0)
    FIELD(0,4,4);settle(ctx);
    FIELD(0,8,8);settle(ctx);
    FIELD(0,4,0);settle(ctx);
    X(0,1,0x20);X(0,5,0x40);X(0,6,0x0c);X(0,7,0xa5);X(0,8,0x96);
    FIELD(9,0x10,0x10);
    FIELD(5,7,4);FIELD(6,7,7);FIELD(5,0x30,0x30);
    X(4,6,0x5e);X(4,5,0x5e);X(4,5,0x5e);
    X(1,0,0x80);FIELD(0x16,0x3f,0);X(1,2,0x40);X(2,0x17,0xdf);
    FIELD(9,15,15);
    X(4,0,0x5e);readings[0]=v;
    X(4,5,0x5e);readings[1]=v;
    X(4,6,0x5e);readings[2]=v;
    X(4,9,0x5e);readings[3]=v;
#undef FIELD
#undef X
    return (readings[0]&12)==8&&(readings[1]&0x37)==0x34&&
           (readings[2]&7)==7&&(readings[3]&15)==15;
}
#endif
