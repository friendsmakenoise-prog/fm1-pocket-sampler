/* SPDX-License-Identifier: GPL-3.0-only
 * FM-1 B-Boy Edition - Hardware Beta 0
 *
 * This deliberately tiny first-boot application uses the externally pinned
 * GPL-3.0 SLOOP FM-1 HAL at build time for proven AC791N hardware access.
 * No sampler/synth/sequencer/flash writes are present in Beta 0.
 *
 * Safety intent:
 *   - initialise only timer, watchdog, LCD and polled control matrix
 *   - make it visually obvious our app booted
 *   - OCT- held at boot enters the stock JieLi UBOOT immediately
 *   - OCT- + OCT+ held for 3 seconds while running enters stock UBOOT
 */
#include <stdint.h>
#include "fm1_time.h"
#include "fm1_sys.h"
#include "fm1_input.h"
#include "fm1_lcd_hw.h"

/* lcd.c is copied into the local .deps tree from the pinned SLOOP dependency. */
#include "lcd.c"

extern uint32_t _data_start[], _data_end[], _data_load[], _bss_start[], _bss_end[];

#define BB_BLACK 0x0000u
#define BB_WHITE 0xFFFFu
#define BB_GREEN 0x07E0u
#define BB_YELLOW 0xFFE0u
#define BB_CYAN 0x07FFu
#define BB_RED 0xF800u
#define BB_DIM 0x39E7u

static uint8_t glyph_row(char c, uint32_t r)
{
    /* Compact 5x7 font, row bits are 0bABCDE. Only characters used by Beta 0. */
    static const uint8_t DIG[10][7] = {
        {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,2,4,8,31},
        {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
        {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},
        {14,17,17,15,1,1,14}
    };
    if (r > 6u) return 0;
    if (c >= '0' && c <= '9') return DIG[(uint32_t)(c-'0')][r];
    switch (c) {
    case 'A': {static const uint8_t a[7]={14,17,17,31,17,17,17}; return a[r];}
    case 'B': {static const uint8_t a[7]={30,17,17,30,17,17,30}; return a[r];}
    case 'C': {static const uint8_t a[7]={14,17,16,16,16,17,14}; return a[r];}
    case 'D': {static const uint8_t a[7]={30,17,17,17,17,17,30}; return a[r];}
    case 'E': {static const uint8_t a[7]={31,16,16,30,16,16,31}; return a[r];}
    case 'F': {static const uint8_t a[7]={31,16,16,30,16,16,16}; return a[r];}
    case 'H': {static const uint8_t a[7]={17,17,17,31,17,17,17}; return a[r];}
    case 'I': {static const uint8_t a[7]={14,4,4,4,4,4,14}; return a[r];}
    case 'K': {static const uint8_t a[7]={17,18,20,24,20,18,17}; return a[r];}
    case 'L': {static const uint8_t a[7]={16,16,16,16,16,16,31}; return a[r];}
    case 'M': {static const uint8_t a[7]={17,27,21,21,17,17,17}; return a[r];}
    case 'N': {static const uint8_t a[7]={17,25,21,19,17,17,17}; return a[r];}
    case 'O': {static const uint8_t a[7]={14,17,17,17,17,17,14}; return a[r];}
    case 'P': {static const uint8_t a[7]={30,17,17,30,16,16,16}; return a[r];}
    case 'R': {static const uint8_t a[7]={30,17,17,30,20,18,17}; return a[r];}
    case 'S': {static const uint8_t a[7]={15,16,16,14,1,1,30}; return a[r];}
    case 'T': {static const uint8_t a[7]={31,4,4,4,4,4,4}; return a[r];}
    case 'U': {static const uint8_t a[7]={17,17,17,17,17,17,14}; return a[r];}
    case 'V': {static const uint8_t a[7]={17,17,17,17,17,10,4}; return a[r];}
    case 'W': {static const uint8_t a[7]={17,17,17,21,21,21,10}; return a[r];}
    case 'Y': {static const uint8_t a[7]={17,17,10,4,4,4,4}; return a[r];}
    case '+': {static const uint8_t a[7]={0,4,4,31,4,4,0}; return a[r];}
    case '-': {static const uint8_t a[7]={0,0,0,31,0,0,0}; return a[r];}
    case ':': {static const uint8_t a[7]={0,4,4,0,4,4,0}; return a[r];}
    case '.': {static const uint8_t a[7]={0,0,0,0,0,6,6}; return a[r];}
    default: return 0;
    }
}

static void draw_char(uint32_t x, uint32_t y, char c, uint16_t color, uint32_t scale)
{
    uint32_t r, col;
    for (r = 0; r < 7u; r++) {
        uint8_t bits = glyph_row(c, r);
        for (col = 0; col < 5u; col++)
            if (bits & (1u << (4u-col)))
                lcd_fill(x + col*scale, y + r*scale, scale, scale, color);
    }
}

static void draw_text(uint32_t x, uint32_t y, const char *s, uint16_t color, uint32_t scale)
{
    while (*s) {
        draw_char(x, y, *s++, color, scale);
        x += 6u * scale;
    }
}

static void hex4(char out[5], uint32_t v)
{
    static const char h[] = "0123456789ABCDEF";
    out[0]=h[(v>>12)&15u]; out[1]=h[(v>>8)&15u]; out[2]=h[(v>>4)&15u]; out[3]=h[v&15u]; out[4]=0;
}

static uint32_t pop32(uint32_t v)
{
    uint32_t n=0;
    while (v) { v &= v-1u; n++; }
    return n;
}

static void dec2(char out[3], uint32_t v)
{
    if (v > 99u) v = 99u;
    out[0]=(char)('0'+v/10u); out[1]=(char)('0'+v%10u); out[2]=0;
}

static void show_static(void)
{
    lcd_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,4,BB_GREEN);
    lcd_fill(0,236,240,4,BB_GREEN);
    draw_text(18,16,"FM-1 B-BOY",BB_WHITE,2);
    draw_text(27,40,"HARDWARE BETA 0",BB_CYAN,1);
    draw_text(54,56,"STOCK V15 BASE",BB_GREEN,1);
    draw_text(18,86,"KEYS:",BB_WHITE,1);
    draw_text(18,104,"BTNS:",BB_WHITE,1);
    draw_text(18,122,"ENC:",BB_WHITE,1);
    draw_text(18,164,"HOLD OCT-+OCT+",BB_YELLOW,1);
    draw_text(30,180,"3S FOR UBOOT",BB_YELLOW,1);
    draw_text(27,210,"NO FLASH WRITES",BB_DIM,1);
    lcd_sync();
}

static void show_live(uint32_t last_enc, int32_t last_dir)
{
    char b[5], k[3], e[5] = {'0',' ','0','0',0};
    uint32_t nk = pop32(fm1_in.notes);
    dec2(k,nk);
    hex4(b,fm1_in.buttons & 0xFFFFu);
    e[0]=(char)('0'+(last_enc%7u));
    e[2]=last_dir < 0 ? '-' : (last_dir > 0 ? '+' : '0');
    e[3]='1';
    lcd_fill(90,82,132,60,BB_BLACK);
    draw_text(96,86,k,nk ? BB_GREEN : BB_WHITE,1);
    draw_text(96,104,b,(fm1_in.buttons&0xFFFFu)?BB_YELLOW:BB_WHITE,1);
    draw_text(96,122,e,last_dir?BB_CYAN:BB_WHITE,1);
    lcd_sync();
}

static void enter_stock_uboot(const char *why)
{
    lcd_fill(0,0,240,240,BB_BLACK);
    draw_text(42,88,"STOCK UBOOT",BB_YELLOW,2);
    draw_text(45,120,why,BB_WHITE,1);
    lcd_sync();
    fm1_delay_ms(250);
    fm1_enter_uboot();
}

static int boot_rescue_requested(void)
{
    uint32_t start=fm1_ticks();
    const uint32_t span=500u*1000u*FM1_TICKS_PER_US;
    uint32_t seen=0, total=0;
    while ((uint32_t)(fm1_ticks()-start) < span) {
        fm1_wdt_feed();
        fm1_input_scan();
        total++;
        if ((fm1_in.buttons & (1u<<FM1_BTN_OCT_DOWN)) &&
            !(fm1_in.buttons & (1u<<FM1_BTN_OCT_UP))) seen++;
    }
    return total && seen*4u > total*3u; /* OCT- alone for >75% of boot window */
}

void fm1_cstart(void)
{
    uint32_t *s,*d;
    uint32_t last_draw,last_enc=0, both_start=0;
    int32_t last_dir=0;

    fm1_time_init();
    fm1_reset_reason();
    fm1_wdt_arm(0x0Du); /* generous watchdog; feed continuously below */

    for (d=_bss_start; d<_bss_end; d++) *d=0;
    for (s=_data_load,d=_data_start; d<_data_end; s++,d++) *d=*s;
    fm1_mailbox_clear();

    lcd_init();
    fm1_input_init();
    if (boot_rescue_requested()) enter_stock_uboot("OCT- BOOT RESCUE");

    show_static();
    show_live(0,0);
    last_draw=fm1_ticks();

    for (;;) {
        uint32_t e;
        uint32_t now;
        uint32_t both;
        fm1_wdt_feed();
        fm1_input_scan();
        now=fm1_ticks();

        for (e=0; e<FM1_NENC; e++) {
            int32_t step=fm1_enc_take(e);
            if (step) { last_enc=e; last_dir=step<0?-1:1; }
        }

        both=(1u<<FM1_BTN_OCT_DOWN)|(1u<<FM1_BTN_OCT_UP);
        if ((fm1_in.buttons & both)==both) {
            if (!both_start) both_start=now;
            if ((uint32_t)(now-both_start) >= 3000u*1000u*FM1_TICKS_PER_US)
                enter_stock_uboot("OCT PAIR RESCUE");
        } else both_start=0;

        if ((uint32_t)(now-last_draw) >= 100u*1000u*FM1_TICKS_PER_US) {
            show_live(last_enc,last_dir);
            last_draw=now;
            last_dir=0;
        }
    }
}
