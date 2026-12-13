/* SPDX-License-Identifier: GPL-3.0-only
 * B229 isolated cold-boot prelude. Uses the same pinned SLOOP HAL as FM835.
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
extern int b228_hold(void);
extern unsigned b228_selftest(void);
extern uint32_t b229_diag_begin[],_bss_end[];
static const char b229_marker[]="B229 ISOLATED CORE1 BOOT TEST";
/* Status is one large white digit on a green (1), red (2/3), or amber
 * (4/6) field. No display or further peripheral activity on hold failure. */
static void b229_show(unsigned result)
{
    static const uint8_t digit[]={0,6,91,79,102,109,125};
    static const uint8_t rect[7][4]={
        {88,56,64,10},{150,64,10,52},{150,124,10,52},
        {88,176,64,10},{80,124,10,52},{80,64,10,52},{88,116,64,10}
    };
    uint16_t color=result==1u?0x07e0u:(result==4u||result==6u?0xfde0u:0xf800u);
    unsigned i;
    lcd_init();
    lcd_fill(0,0,240,240,color);
    for(i=0;i<7u;i++)if(digit[result]&(1u<<i))
        lcd_fill(rect[i][0],rect[i][1],rect[i][2],rect[i][3],0xffffu);
    lcd_sync();
}
void __attribute__((noinline,used)) b229_preboot(void)
{
    uint32_t *d,t0,seen=0,total=0,result,i;
    __asm__ volatile(""::"r"(b229_marker):"memory");
    /* crt0 set stacks and disabled IRQs. Hold before touching BSS. */
    if(!b228_hold())for(;;){}
    /* New storage only. Parent initializes original RAM exactly as before. */
    for(d=b229_diag_begin;d<_bss_end;d++)*d=0;
    fm1_time_init();
    fm1_reset_reason();
    if(fm1_p33_timeouts || !(fm1_boot.p3_rst&1u) ||
       (fm1_boot.p3_rst&0x7cu) || (fm1_boot.rst_src&0x20u))return;
    fm1_wdt_arm(0x0du);
    /* Same IRQ quieting as parent, before any input or LCD activity. */
    __asm__ volatile("cli":::"memory");
    for(i=0;i<32u;i++)*(volatile uint32_t *)(0x1eef100u+4u*i)=0;
    fm1_input_init();
    t0=fm1_ticks();
    while((uint32_t)(fm1_ticks()-t0)<100000u*FM1_TICKS_PER_US && total<4096u){
        fm1_input_scan();total++;
        if((fm1_in.buttons&1u) || (fm1_in.raw[0]&(1u<<4)))return;
        if((fm1_in.buttons&(1u<<FM1_BTN_OCT_UP)) && (fm1_in.raw[1]&(1u<<4)))seen++;
        fm1_wdt_feed();
    }
    if(!total || seen*4u<=total*3u || !(fm1_in.buttons&(1u<<FM1_BTN_OCT_UP)))return;
    {uint32_t errors=fm1_p33_timeouts;
     uint8_t vdc=fm1_p33_read(0x06u)&7u;
     uint8_t sys=fm1_p33_read(0x09u)&15u;
     if(errors!=fm1_p33_timeouts || vdc!=7u || sys!=15u)result=6u;
     else result=b228_selftest();}
    if(result==5u || result==0u || result>6u)for(;;){} /* watchdog, no LCD or normal boot */
    fm1_wdt_feed();
    b229_show(result);
    for(i=0;i<150u;i++){fm1_wdt_feed();fm1_delay_ms(10u);}
    /* Return to crt0; its next call is the unmodified parent fm1_cstart.
     * No diagnostic frame remains on core0's runtime stack. */
}
