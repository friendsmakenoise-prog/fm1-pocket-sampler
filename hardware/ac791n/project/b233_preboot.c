/* SPDX-License-Identifier: GPL-3.0-only
 * B233 direct matrix boot prelude. Uses the same pinned SLOOP HAL as FM835.
 * SLOOP HAL Copyright (C) 2026 Leo Kuroshita, Hugelton Instruments.
 * No original main translation-unit edits, no audio or storage activity.
 */
#include <stdint.h>
#define fm1_p33_timeouts b229_p33_timeouts
#define fm1_boot b229_reset_info
#define fm1_in b229_input
#define fm1_led b229_led
#define fm1_led_dim b229_led_dim
#define fm1_led_bg b229_led_bg
#define fm1_led_bg_ns b229_led_bg_ns
#define fm1__tick_col b229_tick_col
#define fm1_lcd_timeouts b229_lcd_timeouts
#define lcd_small b229_lcd_small
#define lcd_busy b229_lcd_busy
#define lcd_fillbuf b229_lcd_fillbuf
#include "fm1_time.h"
#include "fm1_sys.h"
#define FM1_INPUT_IDLE() ((void)0)
#include "fm1_input.h"
#include "fm1_lcd_hw.h"
#include "lcd.c"
#include "b231_gate.h"
extern int b228_hold(void);
extern unsigned b228_selftest(void);
extern uint32_t b229_diag_begin[],_bss_end[];
static const char b233_marker[]="B233 RAW OCTAVE BOOT GATE";
static void b231_digit(unsigned x,unsigned y,unsigned s,unsigned d)
{
    static const uint8_t digit[16]={63,6,91,79,102,109,125,7,127,111,119,124,57,94,121,113};
    static const uint8_t rect[7][4]={{1,0,5,1},{6,1,1,5},{6,7,1,5},{1,12,5,1},{0,7,1,5},{0,1,1,5},{1,6,5,1}};
    unsigned i;
    for(i=0;i<7u;i++)if(digit[d&15u]&(1u<<i))
        lcd_fill(x+s*rect[i][0],y+s*rect[i][1],s*rect[i][2],s*rect[i][3],0xffffu);
}
/* Display: status; rails; raw OCT+ count / total / final consecutive
 * OCT+ count, in hex; reset registers at bottom. */
static void b233_hex3(unsigned x,unsigned y,unsigned n)
{
    unsigned i;
    for(i=0;i<3u;i++)b231_digit(x+i*19u,y,2u,n>>(8u-4u*i));
}
static void b233_show(unsigned result,uint32_t p3,uint32_t rst,unsigned vdc,unsigned sys,
                      unsigned seen,unsigned total,unsigned stable)
{
    unsigned i;
    uint16_t color=result==1u?0x07e0u:((result==2u||result==3u)?0xf800u:0xfde0u);
    lcd_init();
    lcd_fill(0,0,240,240,color);
    b231_digit(95,5,7,result);
    b231_digit(92,107,2,vdc);b231_digit(128,107,2,sys);
    b233_hex3(12,151,seen);b233_hex3(92,151,total);b233_hex3(172,151,stable);
    b231_digit(4,205,2,p3>>4);b231_digit(24,205,2,p3);
    for(i=0;i<8u;i++)b231_digit(64+i*21,205,2,rst>>(28u-4u*i));
    lcd_sync();
}
/* Bounded TIMER4 wait; an unexpectedly stalled timer fails the gate.
 * Keep original HAL pin setup and column selection; do not run a second
 * key/encoder decoder. Each octave key is on PA8 (packed row bit 4).
 */
static int b233_wait(unsigned us)
{
    uint32_t t=fm1_ticks(),n;
    for(n=0;n<1000000u;n++)
        if((uint32_t)(fm1_ticks()-t)>=us*FM1_TICKS_PER_US)return 1;
    return 0;
}
void __attribute__((noinline,used)) b229_preboot(void)
{
    uint32_t *d,seen=0,total=0,stable=0,result,i,reset_errors,p3,rst,t0;
    unsigned vdc=15u,sys=15u,timer_ok=1u;
    __asm__ volatile(""::"r"(b233_marker):"memory");
    if(!b228_hold())for(;;){}
    for(d=b229_diag_begin;d<_bss_end;d++)*d=0;
    fm1_time_init();
    fm1_reset_reason();
    reset_errors=fm1_p33_timeouts;p3=fm1_boot.p3_rst;rst=fm1_boot.rst_src;
    fm1_wdt_arm(0x0du);
    __asm__ volatile("cli":::"memory");
    for(i=0;i<32u;i++)*(volatile uint32_t *)(0x1eef100u+4u*i)=0;
    fm1_input_init();
    t0=fm1_ticks();
    for(i=0;i<500u;i++){
        unsigned held;
        /* OCT- is column 0, OCT+ is column 1, both PA8.
         * Exactly the same shift-register words as the pinned HAL.
         * Give the matrix 100us to settle, vs original 10us. */
        fm1__sr_word(0xffffu ^ 1u ^ (1u<<11));
        if(!b233_wait(100u)){timer_ok=0;break;}
        if(fm1__rows()&(1u<<4)){fm1__sr_word(0xffffu);return;}
        fm1__sr_word(0xffffu ^ 2u ^ (1u<<12));
        if(!b233_wait(100u)){timer_ok=0;break;}
        held=!!(fm1__rows()&(1u<<4));
        total++;
        if(held){seen++;stable++;}else stable=0;
        fm1__sr_word(0xffffu);
        if(!b233_wait(800u)){timer_ok=0;break;}
        fm1_wdt_feed();
    }
    fm1__sr_word(0xffffu);
    result=b231_gate(reset_errors,p3,rst,seen,total,
                     timer_ok && total==500u && stable>=8u &&
                     (uint32_t)(fm1_ticks()-t0)>=500000u*FM1_TICKS_PER_US);
    /* Read-only rails even if the key gate is rejected. Preserve status
     * 7/8/9 rather than obscure it with a secondary supply result. */
    if(!reset_errors){
        uint32_t errors=fm1_p33_timeouts;
        vdc=fm1_p33_read(0x06u)&7u;
        sys=fm1_p33_read(0x09u)&15u;
        if(errors!=fm1_p33_timeouts){vdc=sys=15u;if(!result)result=6u;}
    }
    if(!result){
        if(vdc!=7u || sys!=15u)result=6u;
        else {
            /* Recheck recovery veto and key immediately before release.
             * The original core1 control and power/protection gates remain. */
            fm1__sr_word(0xffffu ^ 1u ^ (1u<<11));
            if(!b233_wait(100u))result=9u;
            else if(fm1__rows()&(1u<<4)){fm1__sr_word(0xffffu);return;}
            fm1__sr_word(0xffffu ^ 2u ^ (1u<<12));
            if(!b233_wait(100u) || !(fm1__rows()&(1u<<4)))result=9u;
            fm1__sr_word(0xffffu);
            if(!result)result=b228_selftest();
        }
    }
    if(result==5u || result==0u || result>9u)for(;;){}
    fm1_wdt_feed();
    b233_show(result,p3,rst,vdc,sys,seen,total,stable);
    for(i=0;i<500u;i++){fm1_wdt_feed();if(!b233_wait(10000u))break;}
    /* Return to original FM835 startup; no live audio jobs. */
}
