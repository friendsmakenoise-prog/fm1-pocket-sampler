/* SPDX-License-Identifier: GPL-3.0-only
 * B231 observable boot prelude. Uses the same pinned SLOOP HAL as FM835.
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
static const char b231_marker[]="B231 VISIBLE CORE1 BOOT GATES";
static void b231_digit(unsigned x,unsigned y,unsigned s,unsigned d)
{
    static const uint8_t digit[16]={63,6,91,79,102,109,125,7,127,111,119,124,57,94,121,113};
    static const uint8_t rect[7][4]={{1,0,5,1},{6,1,1,5},{6,7,1,5},{1,12,5,1},{0,7,1,5},{0,1,1,5},{1,6,5,1}};
    unsigned i;
    for(i=0;i<7u;i++)if(digit[d&15u]&(1u<<i))
        lcd_fill(x+s*rect[i][0],y+s*rect[i][1],s*rect[i][2],s*rect[i][3],0xffffu);
}
/* Large status digit; two hex reset bytes/words shown separately below.
 * Bottom row is P3_RST (2 digits), then RST_SRC (8 digits).
 * Middle row is VDC14 and SYSVDD (F F if not read). */
static void b231_show(unsigned result,uint32_t p3,uint32_t rst,unsigned vdc,unsigned sys)
{
    unsigned i;
    uint16_t color=result==1u?0x07e0u:((result==2u||result==3u)?0xf800u:0xfde0u);
    lcd_init();
    lcd_fill(0,0,240,240,color);
    b231_digit(85,8,10,result);
    b231_digit(92,153,3,vdc);b231_digit(128,153,3,sys);
    b231_digit(4,205,2,p3>>4);b231_digit(24,205,2,p3);
    for(i=0;i<8u;i++)b231_digit(64+i*21,205,2,rst>>(28u-4u*i));
    lcd_sync();
}
void __attribute__((noinline,used)) b229_preboot(void)
{
    uint32_t *d,t0,seen=0,total=0,result,i,reset_errors,p3,rst;
    unsigned vdc=15u,sys=15u;
    __asm__ volatile(""::"r"(b231_marker):"memory");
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
    while((uint32_t)(fm1_ticks()-t0)<500000u*FM1_TICKS_PER_US && total<4096u){
        fm1_input_scan();total++;
        /* Recovery is always allowed; no five-second delay for OCT-. */
        if((fm1_in.buttons&1u) || (fm1_in.raw[0]&(1u<<4)))return;
        if((fm1_in.buttons&(1u<<FM1_BTN_OCT_UP)) && (fm1_in.raw[1]&(1u<<4)))seen++;
        fm1_wdt_feed();
    }
    if((uint32_t)(fm1_ticks()-t0)<500000u*FM1_TICKS_PER_US)total=0;
    result=b231_gate(reset_errors,p3,rst,seen,total,
                     !!(fm1_in.buttons&(1u<<FM1_BTN_OCT_UP)) && !!(fm1_in.raw[1]&(1u<<4)));
    if(!result){
        uint32_t errors=fm1_p33_timeouts;
        vdc=fm1_p33_read(0x06u)&7u;
        sys=fm1_p33_read(0x09u)&15u;
        if(errors!=fm1_p33_timeouts || vdc!=7u || sys!=15u)result=6u;
        else result=b228_selftest();
    }
    if(result==5u || result==0u || result>9u)for(;;){}
    fm1_wdt_feed();
    b231_show(result,p3,rst,vdc,sys);
    for(i=0;i<500u;i++){fm1_wdt_feed();fm1_delay_ms(10u);}
    /* Return to unmodified FM835 startup; no live audio jobs. */
}
