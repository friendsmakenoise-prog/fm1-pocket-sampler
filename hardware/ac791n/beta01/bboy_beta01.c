/* SPDX-License-Identifier: GPL-3.0-only
 * FM-1 B-Boy Edition - Hardware Beta 0.1 / USB Recovery First
 *
 * This target deliberately remains a tiny bring-up application. Its purpose
 * is to prove boot/display/controls while keeping a NORMAL USB-MIDI update
 * path alive before the musical engine is ported.
 *
 * Safety properties of this source:
 *   - normal and recovery modes both expose USB MIDI + M-UPGRADE handshake
 *   - OCT- held during boot enters the minimal recovery loop directly
 *   - OCT- + OCT+ held for 3 s switches the running app into recovery mode
 *   - M-UPGRADE's 0x7F request may stage ONLY the package's OTA loader area
 *   - the linked application never calls fm1_enter_uboot()/mask-ROM UBOOT
 *   - the 0x7D mask-ROM soft-key is explicitly ignored
 *   - no sampler/project/preset/VM writes exist in this beta
 *
 * Low-level USB/flash/LCD/HAL code is compiled from the externally pinned
 * GPL-3.0 SLOOP FM-1 source at build time (see hardware/ac791n/LICENSING.md).
 */
#include <stdint.h>

#define FELUCCA_OTA 1
#define FELUCCA_CDC 0
#define FELUCCA_UAC 0
#define FELUCCA_OTA_DRYRUN 0
#define FELUCCA_ID "FM-1_801"
#define RING_PUBLISH() __asm__ volatile("" ::: "memory")

#include "fm1_time.h"
#include "fm1_sys.h"
#include "fm1_input.h"
#include "fm1_lcd_hw.h"

/* OTA staging only. No normal application data region is writable in Beta 0.1. */
#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)
#include "fm1_flash.h"

#include "libc.c"
#include "lcd.c"
#include "usb.c"

extern uint32_t _data_start[], _data_end[], _data_load[];
extern uint32_t _bss_start[], _bss_end[];
extern uint32_t _rt_start[], _rt_end[], _rt_load[];

#define BB_BLACK  0x0000u
#define BB_WHITE  0xFFFFu
#define BB_GREEN  0x07E0u
#define BB_YELLOW 0xFFE0u
#define BB_CYAN   0x07FFu
#define BB_RED    0xF800u
#define BB_DIM    0x39E7u

static uint8_t flash_ok;
static uint8_t recovery_mode;
static uint32_t poll_last;
static uint32_t ms_last, ms_frac, ms_now;

static uint8_t glyph_row(char c, uint32_t r)
{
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
    case 'G': {static const uint8_t a[7]={14,17,16,23,17,17,15}; return a[r];}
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
    case 'X': {static const uint8_t a[7]={17,17,10,4,10,17,17}; return a[r];}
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
    out[0]=h[(v>>12)&15u]; out[1]=h[(v>>8)&15u];
    out[2]=h[(v>>4)&15u]; out[3]=h[v&15u]; out[4]=0;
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

static uint32_t bb_ms(void)
{
    uint32_t now = fm1_ticks(), d = now - ms_last;
    ms_last = now;
    ms_now += d / (1000u * FM1_TICKS_PER_US);
    ms_frac += d % (1000u * FM1_TICKS_PER_US);
    ms_now += ms_frac / (1000u * FM1_TICKS_PER_US);
    ms_frac %= 1000u * FM1_TICKS_PER_US;
    return ms_now;
}

static __attribute__((noinline,used)) void bb_recovery_usb_poll(void)
{
    uint32_t now = fm1_ticks();
    fm1_wdt_feed();
    (void)bb_ms();
    if ((uint32_t)(now - poll_last) >= 500u * FM1_TICKS_PER_US) {
        poll_last = now;
        usb_poll();
    }
    /* Beta 0.1 does not consume musical MIDI. Discard non-SysEx events so
       the generic USB driver's note ring can never back-pressure OTA SysEx. */
    mi_r = mi_w;
}

/* ---- ota.c hooks ----------------------------------------------------- */
static uint32_t ota_now_ms(void) { return bb_ms(); }
static void ota_idle(void) { bb_recovery_usb_poll(); }

static int ota_erase(uint32_t off)
{
    uint32_t took;
    if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u) || (off & 0xFFFu))
        return -8;
    return FL_FAR(fl_erase4k_ram)(off, &took);
}

static int ota_prog(uint32_t off, const void *src, uint32_t n)
{
    const uint8_t *p = (const uint8_t *)src;
    if (!FL_IN(off, n, 0x000E0000u, 0x000E5000u))
        return -8;
    while (n) {
        uint32_t took, k = 256u - (off & 0xFFu);
        int rc;
        if (k > n) k = n;
        rc = FL_FAR(fl_prog_ram)(off, p, k, &took);
        if (rc) return rc;
        off += k; p += k; n -= k;
        fm1_wdt_feed();
    }
    return 0;
}

static int ota_fread(uint32_t off, void *dst, uint32_t n)
{
    return FL_FAR(fl_read_ram)(off, (uint8_t *)dst, n);
}

static void show_recovery(void)
{
    lcd_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,4,BB_CYAN);
    lcd_fill(0,236,240,4,BB_CYAN);
    draw_text(18,18,"FM-1 B-BOY",BB_WHITE,2);
    draw_text(36,48,"HARDWARE BETA 0.1",BB_CYAN,1);
    draw_text(48,82,"USB RECOVERY",BB_YELLOW,2);
    draw_text(27,116,"M-UPGRADE READY",flash_ok?BB_GREEN:BB_RED,1);
    draw_text(24,142,"IDENTITY FM-1_801",BB_WHITE,1);
    draw_text(24,174,"OCT PAIR LOCKED",BB_DIM,1);
    draw_text(30,204,"NO MUSIC ENGINE",BB_DIM,1);
    lcd_sync();
}

static void ota_show(uint32_t step, int32_t code)
{
    (void)code;
    lcd_fill(0,0,240,240,BB_BLACK);
    draw_text(30,44,"USB RECOVERY",BB_CYAN,2);
    if (step == 1u) draw_text(48,92,"PACKAGE",BB_WHITE,2);
    else if (step == 2u) draw_text(36,92,"CHECK HEAD",BB_WHITE,2);
    else if (step == 3u) draw_text(48,92,"LOADER",BB_WHITE,2);
    else if (step == 4u) draw_text(42,92,"CONFIRM",BB_WHITE,2);
    else if (step == 5u) draw_text(36,92,"RESTART",BB_GREEN,2);
    else if (step >= 9u) draw_text(48,92,"FAILED",BB_RED,2);
    draw_text(30,140,"DO NOT UNPLUG",BB_YELLOW,1);
    lcd_sync();
}

static void ota_commit(const uint8_t *parm)
{
    usb_detach();
    fm1_delay_ms(30);
    fm1_enter_update(parm);  /* stock-compatible staged loader, NOT mask-ROM UBOOT */
}

#include "ota.c"

/* Named, no-inline anchors form part of the live recovery path.
 * Upstream ota_service()/ota_session()/usb_poll() are static and may be
 * inlined at -Os, so their symbol names are NOT a reliable link-time gate.
 * These wrappers are ours, are actually called below, and therefore give
 * the validator deterministic evidence that the three recovery paths
 * survived optimisation and linker GC. */
static __attribute__((noinline,used)) void bb_recovery_ota_service(void)
{
    ota_service();
}

static __attribute__((noinline,used)) int bb_recovery_ota_session(void)
{
    return ota_session();
}

/* --------------------------------------------------------------------- */
static void show_normal(void)
{
    lcd_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,4,BB_GREEN);
    lcd_fill(0,236,240,4,BB_GREEN);
    draw_text(18,16,"FM-1 B-BOY",BB_WHITE,2);
    draw_text(36,42,"HARDWARE BETA 0.1",BB_CYAN,1);
    draw_text(42,60,"USB RECOVERY ON",BB_GREEN,1);
    draw_text(18,88,"KEYS:",BB_WHITE,1);
    draw_text(18,106,"BTNS:",BB_WHITE,1);
    draw_text(18,124,"ENC:",BB_WHITE,1);
    draw_text(18,164,"HOLD OCT-+OCT+",BB_YELLOW,1);
    draw_text(30,180,"3S USB RESCUE",BB_YELLOW,1);
    draw_text(24,210,"MASK UBOOT OFF",BB_DIM,1);
    lcd_sync();
}

static void show_live(uint32_t last_enc, int32_t last_dir)
{
    char b[5], k[3], e[5] = {'0',' ','0','1',0};
    uint32_t nk = pop32(fm1_in.notes);
    dec2(k,nk);
    hex4(b,fm1_in.buttons & 0xFFFFu);
    e[0]=(char)('0'+(last_enc%7u));
    e[2]=last_dir < 0 ? '-' : (last_dir > 0 ? '+' : '0');
    lcd_fill(90,82,132,62,BB_BLACK);
    draw_text(96,88,k,nk ? BB_GREEN : BB_WHITE,1);
    draw_text(96,106,b,(fm1_in.buttons&0xFFFFu)?BB_YELLOW:BB_WHITE,1);
    draw_text(96,124,e,last_dir?BB_CYAN:BB_WHITE,1);
    lcd_sync();
}

static int boot_recovery_requested(void)
{
    uint32_t start=fm1_ticks(), seen=0, total=0;
    const uint32_t span=500u*1000u*FM1_TICKS_PER_US;
    while ((uint32_t)(fm1_ticks()-start) < span) {
        fm1_wdt_feed();
        fm1_input_scan();
        total++;
        if ((fm1_in.buttons & (1u<<FM1_BTN_OCT_DOWN)) &&
            !(fm1_in.buttons & (1u<<FM1_BTN_OCT_UP))) seen++;
    }
    return total && seen*4u > total*3u;
}

static void service_update(void)
{
    bb_recovery_usb_poll();
    usb_retry(bb_ms());
    bb_recovery_ota_service();

    /* The generic upstream USB layer recognises a separate 0x7D soft key for
       mask-ROM UBOOT. Beta 0.1 intentionally does NOT honour it: that route
       needs the external Transporter hardware we are trying not to depend on. */
    if (usb.uboot_req) {
        usb.uboot_req = 0;
        if (recovery_mode) show_recovery(); else show_normal();
    }

    if (usb.ota_req) {
        usb.ota_req = 0;
        if (flash_ok) {
            (void)bb_recovery_ota_session();
        } else {
            ota_show(9u, -99);
            fm1_delay_ms(1200);
        }
        if (recovery_mode) show_recovery(); else show_normal();
    }
}

static void recovery_loop(void)
{
    recovery_mode = 1;
    show_recovery();
    for (;;) {
        fm1_wdt_feed();
        service_update();
    }
}

static void normal_loop(void)
{
    uint32_t last_draw=fm1_ticks(), last_enc=0, both_start=0;
    int32_t last_dir=0;
    show_normal();
    show_live(0,0);
    for (;;) {
        uint32_t e, now, both;
        service_update();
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
                recovery_loop();
        } else {
            both_start=0;
        }

        if ((uint32_t)(now-last_draw) >= 100u*1000u*FM1_TICKS_PER_US) {
            show_live(last_enc,last_dir);
            last_draw=now;
            last_dir=0;
        }
    }
}

void fm1_cstart(void)
{
    uint32_t *s,*d;

    fm1_time_init();
    fm1_reset_reason();
    fm1_wdt_arm(0x0Du);

    for (d=_bss_start; d<_bss_end; d++) *d=0;
    for (s=_rt_load,d=_rt_start; d<_rt_end; s++,d++) *d=*s;
    for (s=_data_load,d=_data_start; d<_data_end; s++,d++) *d=*s;
    fm1_mailbox_clear();

    lcd_init();
    fm1_input_init();

    /* Check the NOR device before exposing an update action. */
    flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;

    poll_last = ms_last = fm1_ticks();
    usb_start();

    if (boot_recovery_requested())
        recovery_loop();
    normal_loop();
}
