/* SPDX-License-Identifier: GPL-3.0-only
 * FM-1 B-Boy Edition - Hardware Beta 1 / Native Audio Bring-Up
 *
 * Beta 1 deliberately adds only the smallest musical hardware proof on top of
 * the already-proven Beta 0.1 recovery shell:
 *   - native ALNK0/I2S -> external codec output
 *   - low-level triangle test tone from the 27-key physical keybed
 *   - MASTER pot scales the tone in software
 *   - USB/M-UPGRADE application recovery remains available in normal mode,
 *     on OCT- at boot, and on OCT- + OCT+ held for 3 s
 *
 * Audio register bring-up follows the GPL-3.0-only SLOOP FM-1 HAL pinned by
 * this project (isod89/sloop-fm1 d691ba7b2d922f1a1f41a3622cffe29ce41c5506).
 * This first tone build intentionally polls the DMA half-buffer flag instead
 * of adding the full production audio IRQ/timer scheduler. That keeps the
 * recovery surface almost identical to Beta 0.1 while proving the codec path.
 */
#include <stdint.h>

#define FELUCCA_OTA 1
#define FELUCCA_CDC 0
#define FELUCCA_UAC 0
#define FELUCCA_OTA_DRYRUN 0
#define FELUCCA_ID "FM-1_810"
#define RING_PUBLISH() __asm__ volatile("" ::: "memory")

#include "fm1_time.h"
#include "fm1_sys.h"

static void bb_audio_service(void);
#define FM1_INPUT_IDLE() bb_audio_service()
#include "fm1_input.h"
#include "fm1_adc.h"
#include "fm1_lcd_hw.h"

/* OTA staging only. No normal application data region is writable in Beta 1. */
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

/* ---------------------------------------------------------------------
 * Minimal native audio bring-up.
 *
 * This is the same hardware path used by the pinned SLOOP HAL, without the
 * interrupt attachment. The DMA runs normally; Beta 1 services whichever
 * 256-frame half has become free from the foreground loop. CPU interrupt
 * sources are cleared once at boot, so a helper that executes STI cannot
 * accidentally vector into an inherited SPL handler.
 */
#define BB_ALNK 0x12E00u
#define BB_ALNK_CON0 (*(volatile uint16_t *)(BB_ALNK + 0x00u))
#define BB_ALNK_CON1 (*(volatile uint16_t *)(BB_ALNK + 0x04u))
#define BB_ALNK_CON2 (*(volatile uint8_t *)(BB_ALNK + 0x08u))
#define BB_ALNK_CON3 (*(volatile uint8_t *)(BB_ALNK + 0x0Cu))
#define BB_ALNK_ADR3 (*(volatile uint32_t *)(BB_ALNK + 0x1Cu))
#define BB_ALNK_LEN (*(volatile uint16_t *)(BB_ALNK + 0x20u))
#define BB_CLK_CON2 (*(volatile uint32_t *)0x10014u)
#define BB_IOMAP_CON5 (*(volatile uint32_t *)0x51030u)
#define BB_AUDIO_HALF 0x80u
#define BB_HALF_FRAMES 256u
#define BB_HALF_WORDS (BB_HALF_FRAMES * 2u)
#define BB_OUT_SHIFT 7
#define BB_TONE_LEVEL 512u       /* deliberately conservative: ~-18 dB before MASTER */

static int32_t bb_abuf[2u * BB_HALF_WORDS] __attribute__((aligned(4)));
static volatile uint8_t bb_audio_started;
static volatile uint32_t bb_tone_inc;
static volatile uint32_t bb_tone_target;
static volatile uint32_t bb_master_q12;
static volatile uint32_t bb_audio_halves;
static volatile uint8_t bb_tone_key = 0xFFu;
static uint32_t bb_tone_phase;
static int32_t bb_tone_level;

/* 32-bit phase increments for physical F3..G5 (MIDI 53..79), FS=44.1 kHz. */
static const uint32_t BB_NOTE_INC[27] = {
    0x01037D73u, 0x0112EB8Du, 0x01234489u, 0x01349660u, 0x0146EFDDu,
    0x015A60ADu, 0x016EF96Eu, 0x0184CBB7u, 0x019BEA2Eu, 0x01B46893u,
    0x01CE5BD3u, 0x01E9DA1Au, 0x0206FAE6u, 0x0225D71Au, 0x02468913u,
    0x02692CC0u, 0x028DDFB9u, 0x02B4C15Bu, 0x02DDF2DCu, 0x0309976Eu,
    0x0337D45Bu, 0x0368D125u, 0x039CB7A6u, 0x03D3B434u, 0x040DF5CDu,
    0x044BAE34u, 0x048D1225u
};

static void bb_irq_quiet(void)
{
    uint32_t i;
    __asm__ volatile("cli" ::: "memory");
    for (i = 0; i < 32u; i++)
        *(volatile uint32_t *)(0x1EEF100u + 4u * i) = 0;
}

static void bb_pc_out(uint32_t bit, int v)
{
    uint32_t m = 1u << bit;
    FM1_PR(FM1_PC, FM1_DIE) |= m;
    if (v)
        FM1_PR(FM1_PC, FM1_OUT) |= m;
    else
        FM1_PR(FM1_PC, FM1_OUT) &= ~m;
    FM1_PR(FM1_PC, FM1_DIR) &= ~m;
}

static __attribute__((noinline,used)) void bb_audio_init(void)
{
    uint32_t i;
    bb_audio_started = 0;
    for (i = 0; i < 2u * BB_HALF_WORDS; i++)
        bb_abuf[i] = 0;

    bb_pc_out(6, 0);
    fm1_delay_ms(5);
    BB_ALNK_CON0 = 0;
    BB_ALNK_CON1 = 0;
    BB_ALNK_CON2 = 0;
    BB_ALNK_CON3 = 0;
    BB_IOMAP_CON5 &= ~0xC0u;
    BB_ALNK_CON3 |= 3u;
    bb_pc_out(0, 1);
    BB_ALNK_CON0 |= 0x100u;
    bb_pc_out(2, 1);
    bb_pc_out(1, 1);
    BB_ALNK_CON0 |= 0x80u;
    BB_ALNK_CON0 &= ~0x40u;
    BB_ALNK_LEN = BB_HALF_WORDS;
    BB_ALNK_CON0 &= ~0x400u;
    BB_ALNK_CON0 &= ~0x200u;
    BB_CLK_CON2 &= 0xFFFFF0FFu;
    BB_ALNK_CON3 &= ~0x1Cu;
    BB_ALNK_CON3 = (uint8_t)((BB_ALNK_CON3 & 0x1Fu) | 0x80u);
    BB_ALNK_CON1 |= 1u << 12;
    BB_ALNK_CON1 |= 1u << 14;
    BB_ALNK_ADR3 = (uint32_t)(uintptr_t)bb_abuf;
    bb_pc_out(6, 1);
    BB_ALNK_CON1 &= ~(1u << 15);
    BB_ALNK_CON2 = 0x0Fu;
    BB_ALNK_CON0 |= 0x800u;
    fm1_delay_ms(5);
    bb_pc_out(6, 1);
    bb_audio_started = 1;
}

static __attribute__((noinline,used)) void bb_audio_stop(void)
{
    /* Boot recovery can call this before ALNK0 has ever been configured.
       In that case leave the audio peripheral completely untouched. */
    if (bb_audio_started)
        BB_ALNK_CON0 &= ~0x800u;
    bb_audio_started = 0;
    bb_tone_target = 0;
    bb_tone_level = 0;
}

static uint8_t bb_audio_pending(void) { return BB_ALNK_CON2; }
static uint32_t bb_audio_free_half(void) { return ((BB_ALNK_CON0 >> 15) & 1u) ^ 1u; }
static void bb_audio_ack_half(void) { BB_ALNK_CON2 |= 0x08u; }
static void bb_audio_ack_aux(uint8_t p)
{
    if (p & 0x10u) BB_ALNK_CON2 |= 1u;
    if (p & 0x20u) BB_ALNK_CON2 |= 2u;
    if (p & 0x40u) BB_ALNK_CON2 |= 4u;
}

static void bb_audio_fill(int32_t *out)
{
    uint32_t i, inc = bb_tone_inc, target = bb_tone_target, master = bb_master_q12;
    int32_t level = bb_tone_level;
    uint32_t phase = bb_tone_phase;

    for (i = 0; i < BB_HALF_FRAMES; i++) {
        int32_t s = 0;
        if ((uint32_t)level < target) {
            level += 4;
            if ((uint32_t)level > target) level = (int32_t)target;
        } else if ((uint32_t)level > target) {
            level -= 8;
            if (level < (int32_t)target) level = (int32_t)target;
        }

        if (level > 0 && inc) {
            uint32_t p;
            int32_t tri;
            phase += inc;
            p = phase >> 16;
            if (p < 32768u)
                tri = ((int32_t)p << 1) - 32767;
            else
                tri = ((int32_t)(65535u - p) << 1) - 32767;
            s = (tri * level) >> 12;
            s = (s * (int32_t)master) >> 12;
        }
        out[2u * i] = s << BB_OUT_SHIFT;
        out[2u * i + 1u] = s << BB_OUT_SHIFT;
    }
    bb_tone_phase = phase;
    bb_tone_level = level;
}

static __attribute__((noinline,used)) void bb_audio_service(void)
{
    uint8_t p;
    uint32_t half;
    if (!bb_audio_started)
        return;
    p = bb_audio_pending();
    bb_audio_ack_aux(p);
    if (!(p & BB_AUDIO_HALF))
        return;
    half = bb_audio_free_half();
    bb_audio_fill(&bb_abuf[half * BB_HALF_WORDS]);
    bb_audio_ack_half();
    bb_audio_halves++;
}

static void bb_tone_from_keys(uint32_t notes)
{
    uint32_t k;
    if (!notes) {
        bb_tone_target = 0;
        bb_tone_key = 0xFFu;
        return;
    }
    for (k = 0; k < 27u; k++)
        if (notes & (1u << k))
            break;
    if (k >= 27u) {
        bb_tone_target = 0;
        bb_tone_key = 0xFFu;
        return;
    }
    bb_tone_key = (uint8_t)k;
    bb_tone_inc = BB_NOTE_INC[k];
    bb_tone_target = BB_TONE_LEVEL;
}

/* --------------------------------------------------------------------- */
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
        for (col = 0; col < 5u; col++) {
            if (bits & (1u << (4u-col)))
                lcd_fill(x + col*scale, y + r*scale, scale, scale, color);
            bb_audio_service();
        }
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
    bb_audio_service();
    (void)bb_ms();
    if ((uint32_t)(now - poll_last) >= 500u * FM1_TICKS_PER_US) {
        poll_last = now;
        usb_poll();
    }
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
    bb_audio_stop();
    lcd_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,4,BB_CYAN);
    lcd_fill(0,236,240,4,BB_CYAN);
    draw_text(18,18,"FM-1 B-BOY",BB_WHITE,2);
    draw_text(42,48,"HARDWARE BETA 1",BB_CYAN,1);
    draw_text(48,82,"USB RECOVERY",BB_YELLOW,2);
    draw_text(27,116,"M-UPGRADE READY",flash_ok?BB_GREEN:BB_RED,1);
    draw_text(24,142,"IDENTITY FM-1_810",BB_WHITE,1);
    draw_text(24,174,"OCT PAIR LOCKED",BB_DIM,1);
    draw_text(30,204,"AUDIO STOPPED",BB_DIM,1);
    lcd_sync();
}

static void ota_show(uint32_t step, int32_t code)
{
    (void)code;
    bb_audio_stop();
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
    bb_audio_stop();
    usb_detach();
    fm1_delay_ms(30);
    fm1_enter_update(parm);
}

#include "ota.c"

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
    draw_text(18,14,"FM-1 B-BOY",BB_WHITE,2);
    draw_text(42,40,"HARDWARE BETA 1",BB_CYAN,1);
    draw_text(48,56,"USB RECOVERY ON",BB_GREEN,1);
    draw_text(60,76,"AUDIO READY",BB_YELLOW,1);
    draw_text(18,100,"MIDI:",BB_WHITE,1);
    draw_text(18,118,"KEYS:",BB_WHITE,1);
    draw_text(18,136,"BTNS:",BB_WHITE,1);
    draw_text(18,154,"ENC:",BB_WHITE,1);
    draw_text(18,180,"HOLD OCT-+OCT+",BB_YELLOW,1);
    draw_text(30,196,"3S USB RESCUE",BB_YELLOW,1);
    draw_text(30,218,"MASTER START LOW",BB_DIM,1);
    lcd_sync();
}

static void show_live(uint32_t last_enc, int32_t last_dir)
{
    char b[5], k[3], n[3], e[5] = {'0',' ','0','1',0};
    uint32_t nk = pop32(fm1_in.notes);
    dec2(k,nk);
    if (bb_tone_key < 27u)
        dec2(n, 53u + bb_tone_key);
    else {
        n[0]='-'; n[1]='-'; n[2]=0;
    }
    hex4(b,fm1_in.buttons & 0xFFFFu);
    e[0]=(char)('0'+(last_enc%7u));
    e[2]=last_dir < 0 ? '-' : (last_dir > 0 ? '+' : '0');
    lcd_fill(90,94,132,78,BB_BLACK);
    draw_text(96,100,n,bb_tone_key < 27u ? BB_GREEN : BB_WHITE,1);
    draw_text(96,118,k,nk ? BB_GREEN : BB_WHITE,1);
    draw_text(96,136,b,(fm1_in.buttons&0xFFFFu)?BB_YELLOW:BB_WHITE,1);
    draw_text(96,154,e,last_dir?BB_CYAN:BB_WHITE,1);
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

    if (usb.uboot_req) {
        usb.uboot_req = 0;
        if (recovery_mode) show_recovery(); else show_normal();
    }

    if (usb.ota_req) {
        uint8_t was_audio = bb_audio_started;
        usb.ota_req = 0;
        bb_audio_stop();
        if (flash_ok) {
            (void)bb_recovery_ota_session();
        } else {
            ota_show(9u, -99);
            fm1_delay_ms(1200);
        }
        if (recovery_mode) {
            show_recovery();
        } else {
            show_normal();
            show_live(0,0);
            if (was_audio)
                bb_audio_init();
        }
    }
}

static void recovery_loop(void)
{
    recovery_mode = 1;
    bb_audio_stop();
    show_recovery();
    for (;;) {
        fm1_wdt_feed();
        service_update();
    }
}

static void normal_loop(void)
{
    uint32_t last_draw=fm1_ticks(), last_adc=0, last_notes=0xFFFFFFFFu, last_enc=0, both_start=0;
    int32_t last_dir=0;
    for (;;) {
        uint32_t e, now, both, notes;
        service_update();
        bb_audio_service();
        fm1_input_scan();
        bb_audio_service();
        now=fm1_ticks();
        notes=fm1_in.notes & 0x07FFFFFFu;
        bb_tone_from_keys(notes);

        if ((uint32_t)(now-last_adc) >= 10000u*FM1_TICKS_PER_US) {
            int32_t a=fm1_adc_read(FM1_ADC_MASTER);
            if (a >= 0) {
                uint32_t q=(uint32_t)a;
                q=(q*q)>>8;
                if (q > 4096u) q=4096u;
                bb_master_q12=q;
            }
            last_adc=now;
        }

        for (e=0; e<FM1_NENC; e++) {
            /* Polled build: no input ISR owns this state, so do not use the
               helper that momentarily enables global CPU interrupts. */
            int32_t step=fm1_in.enc_steps[e];
            fm1_in.enc_steps[e]=0;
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

        /* Draw once immediately on a note-state change; otherwise keep screen
           traffic sparse so the foreground audio proof has maximum margin. */
        if (notes != last_notes ||
            (!notes && (uint32_t)(now-last_draw) >= 250u*1000u*FM1_TICKS_PER_US)) {
            show_live(last_enc,last_dir);
            last_draw=now;
            last_notes=notes;
            last_dir=0;
        }
        bb_audio_service();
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
    bb_irq_quiet();

    lcd_init();
    fm1_input_init();

    flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;

    poll_last = ms_last = fm1_ticks();
    usb_start();

    if (boot_recovery_requested())
        recovery_loop();

    /* Draw the large static screen before DMA starts; subsequent redraws are
       deliberately small/sparse in this first foreground-audio bring-up. */
    show_normal();
    show_live(0,0);
    fm1_adc_init();
    bb_master_q12 = 0;            /* silence until the first real MASTER reading */
    bb_audio_init();
    normal_loop();
}
