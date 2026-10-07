/* SPDX-License-Identifier: GPL-3.0-only
 * FM-1 B-Boy Edition - Hardware Beta 3.1 / msfa LCD Drain Guard
 *
 * Beta 3.1 keeps the hardware-proven audio and application USB
 * recovery path from Beta 3, and hardens the LCD/audio guard around the
 * compact C port of the low-level Google msfa/Dexed DX7 voice path.
 *
 * Bring-up scope:
 *   - one monophonic real msfa/DX7 voice
 *   - exact msfa 32-algorithm routing and operator kernels
 *   - exact msfa operator envelopes, sine/exp2/frequency LUT behavior
 *   - Dexed's 155-byte INIT VOICE VCED patch (algorithm 1, feedback 0)
 *   - 64-sample msfa blocks, four per 256-frame ALNK0 half-buffer
 *   - 27-key last-note priority, MASTER scaling and FMUS timing
 *   - two-silent-half LCD drain guard and all proven M-UPGRADE recovery paths
 *
 * INIT VOICE has zero LFO depth and neutral pitch-EG levels, so LFO/pitch-EG
 * are deliberately deferred without changing this frozen patch's behavior.
 * Arbitrary VCED/VMEM, SysEx, full fine/detune, controllers and polyphony are
 * later milestones. The final hardware image links GPL-3.0-only SLOOP HAL code;
 * see hardware/ac791n/LICENSING.md and beta3/MSFA_PROVENANCE.md.
 */
#include <stdint.h>

#define FELUCCA_OTA 1
#define FELUCCA_CDC 0
#define FELUCCA_UAC 0
#define FELUCCA_OTA_DRYRUN 0
#define FELUCCA_ID "FM-1_831"
#define RING_PUBLISH() __asm__ volatile("" ::: "memory")

#include "fm1_time.h"
#include "fm1_sys.h"

static void bb_audio_service(void);
#define FM1_INPUT_IDLE() bb_audio_service()
#include "fm1_input.h"
#include "fm1_adc.h"
#include "fm1_lcd_hw.h"

/* OTA staging only. No normal application data region is writable in Beta 3. */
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
 * Beta 3.1 native audio + first real msfa/DX7 voice.
 *
 * The ALNK0/codec/recovery path is unchanged from the hardware-proven Beta 2.x
 * builds. The temporary B-Boy FM renderer is replaced by a compact C port of
 * the low-level Google msfa/Dexed DX7 core. It renders in the native msfa
 * 64-sample block size; four blocks fill each 256-frame hardware half-buffer.
 *
 * Frozen diagnostic patch: Dexed INIT VOICE (155-byte VCED), algorithm 1,
 * feedback 0. LFO depth is zero and pitch-EG levels are neutral, so those
 * modules are intentionally deferred without changing this patch's behavior.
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
#define BB_AUDIO_HALF_US ((BB_HALF_FRAMES * 1000000u) / 44100u)
#define BB_MSFA_OUTPUT_SHIFT 6

#include "bboy_msfa_core.h"

static int32_t bb_abuf[2u * BB_HALF_WORDS] __attribute__((aligned(4)));
static int32_t bb_msfa_block[BB_MSFA_N];
static bb_msfa_voice_t bb_voice;
static volatile uint8_t bb_audio_started;
static volatile uint32_t bb_master_q12;
static volatile uint32_t bb_audio_halves;
static volatile uint32_t bb_fm_last_us;
static volatile uint32_t bb_fm_peak_us;
static volatile uint8_t bb_last_key = 0xFFu;
static uint32_t bb_prev_notes;
static uint32_t bb_key_age[27];
static uint32_t bb_key_serial;

/* Exact Dexed resetToInitVoice() VCED payload: 155 bytes. */
static const uint8_t BB_DX7_INIT_VOICE[155] = {
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,99,0,1,0,7,
    99,99,99,99,50,50,50,50,0,0,1,35,0,0,0,1,0,3,24,
    73,78,73,84,32,86,79,73,67,69
};
_Static_assert(sizeof(BB_DX7_INIT_VOICE) == 155u, "DX7 INIT VOICE VCED length");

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
    if (v) FM1_PR(FM1_PC, FM1_OUT) |= m;
    else FM1_PR(FM1_PC, FM1_OUT) &= ~m;
    FM1_PR(FM1_PC, FM1_DIR) &= ~m;
}

static __attribute__((noinline,used)) void bb_audio_init(void)
{
    uint32_t i;
    bb_audio_started = 0;
    for (i = 0; i < 2u * BB_HALF_WORDS; i++) bb_abuf[i] = 0;
    bb_pc_out(6, 0); fm1_delay_ms(5);
    BB_ALNK_CON0 = 0; BB_ALNK_CON1 = 0; BB_ALNK_CON2 = 0; BB_ALNK_CON3 = 0;
    BB_IOMAP_CON5 &= ~0xC0u; BB_ALNK_CON3 |= 3u; bb_pc_out(0, 1);
    BB_ALNK_CON0 |= 0x100u; bb_pc_out(2, 1); bb_pc_out(1, 1);
    BB_ALNK_CON0 |= 0x80u; BB_ALNK_CON0 &= ~0x40u;
    BB_ALNK_LEN = BB_HALF_WORDS; BB_ALNK_CON0 &= ~0x400u; BB_ALNK_CON0 &= ~0x200u;
    BB_CLK_CON2 &= 0xFFFFF0FFu; BB_ALNK_CON3 &= ~0x1Cu;
    BB_ALNK_CON3 = (uint8_t)((BB_ALNK_CON3 & 0x1Fu) | 0x80u);
    BB_ALNK_CON1 |= 1u << 12; BB_ALNK_CON1 |= 1u << 14;
    BB_ALNK_ADR3 = (uint32_t)(uintptr_t)bb_abuf;
    bb_pc_out(6, 1); BB_ALNK_CON1 &= ~(1u << 15); BB_ALNK_CON2 = 0x0Fu;
    BB_ALNK_CON0 |= 0x800u; fm1_delay_ms(5); bb_pc_out(6, 1);
    bb_audio_started = 1;
}

static __attribute__((noinline,used)) void bb_audio_stop(void)
{
    uint32_t i;
    if (bb_audio_started) BB_ALNK_CON0 &= ~0x800u;
    bb_audio_started = 0; bb_prev_notes = 0; bb_last_key = 0xFFu;
    for (i = 0; i < sizeof(bb_voice); i++) ((uint8_t *)&bb_voice)[i] = 0;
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

static __attribute__((noinline,used)) uint8_t bb_fm_voice_active(void)
{
    return bb_msfa_voice_active(&bb_voice);
}

static __attribute__((noinline,used)) uint32_t bb_fm_active_count(void)
{
    return bb_fm_voice_active() ? 1u : 0u;
}

/* Two full post-release ALNK0 services replace both ping-pong halves with silence. */
static __attribute__((noinline,used)) uint8_t bb_lcd_drain_ready(uint32_t start_half)
{
    return (uint8_t)((uint32_t)(bb_audio_halves - start_half) >= 2u);
}

static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)
{
    if (key >= 27u) return;
    bb_last_key = (uint8_t)key;
    bb_msfa_voice_init(&bb_voice, BB_DX7_INIT_VOICE, (uint8_t)(53u + key), 100u);
}

static __attribute__((noinline,used)) void bb_fm_note_off_key(uint32_t key)
{
    if (bb_voice.initialised && bb_voice.held && bb_voice.key == (uint8_t)(53u + key))
        bb_msfa_voice_keyup(&bb_voice);
}

static int32_t bb_clip24(int32_t x)
{
    if (x > 0x007FFFFF) return 0x007FFFFF;
    if (x < -0x00800000) return -0x00800000;
    return x;
}

static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t b, i, pos = 0;
    int32_t master = (int32_t)bb_master_q12;
    for (b = 0; b < BB_HALF_FRAMES / BB_MSFA_N; b++) {
        if (bb_msfa_voice_active(&bb_voice)) bb_msfa_voice_compute(&bb_voice, bb_msfa_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;
        for (i = 0; i < BB_MSFA_N; i++, pos++) {
            int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;
            s = (int32_t)(((int64_t)s * master) >> 12);
            s = bb_clip24(s);
            out[2u * pos] = s;
            out[2u * pos + 1u] = s;
        }
    }
}

static __attribute__((noinline,used)) void bb_audio_service(void)
{
    uint8_t p; uint32_t half, t0, us;
    if (!bb_audio_started) return;
    p = bb_audio_pending(); bb_audio_ack_aux(p);
    if (!(p & BB_AUDIO_HALF)) return;
    half = bb_audio_free_half(); t0 = fm1_ticks();
    bb_fm_render(&bb_abuf[half * BB_HALF_WORDS]);
    us = (fm1_ticks() - t0) / FM1_TICKS_PER_US;
    bb_fm_last_us = us; if (us > bb_fm_peak_us) bb_fm_peak_us = us;
    bb_audio_ack_half(); bb_audio_halves++;
}

static uint32_t bb_first_key(uint32_t bits)
{
    uint32_t k; for (k = 0; k < 27u; k++) if (bits & (1u << k)) return k; return 27u;
}

static uint32_t bb_newest_held(uint32_t notes)
{
    uint32_t k, best = 27u, age = 0;
    for (k = 0; k < 27u; k++) if ((notes & (1u << k)) && bb_key_age[k] >= age) { age = bb_key_age[k]; best = k; }
    return best;
}

static void bb_fm_from_keys(uint32_t notes)
{
    uint32_t released = bb_prev_notes & ~notes;
    uint32_t pressed = notes & ~bb_prev_notes;
    uint32_t k, newest_pressed = 27u;
    if (pressed && bb_prev_notes == 0u && !bb_fm_voice_active()) bb_fm_peak_us = 0;
    while (released) {
        k = bb_first_key(released); if (k >= 27u) break;
        bb_fm_note_off_key(k); released &= ~(1u << k);
    }
    while (pressed) {
        k = bb_first_key(pressed); if (k >= 27u) break;
        bb_key_age[k] = ++bb_key_serial; newest_pressed = k; pressed &= ~(1u << k);
    }
    if (newest_pressed < 27u) {
        bb_fm_note_on(newest_pressed);
    } else if (bb_voice.initialised && !bb_voice.held && notes) {
        k = bb_newest_held(notes); if (k < 27u) bb_fm_note_on(k);
    }
    bb_prev_notes = notes;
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
    draw_text(42,48,"HARDWARE BETA 3",BB_CYAN,1);
    draw_text(48,82,"USB RECOVERY",BB_YELLOW,2);
    draw_text(27,116,"M-UPGRADE READY",flash_ok?BB_GREEN:BB_RED,1);
    draw_text(24,142,"IDENTITY FM-1_830",BB_WHITE,1);
    draw_text(24,174,"OCT PAIR LOCKED",BB_DIM,1);
    draw_text(30,204,"FM ENGINE STOPPED",BB_DIM,1);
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
    draw_text(36,40,"HARDWARE BETA 3.1",BB_CYAN,1);
    draw_text(48,56,"USB RECOVERY ON",BB_GREEN,1);
    draw_text(48,76,"MSFA CORE READY",BB_YELLOW,1);
    draw_text(18,100,"NOTE:",BB_WHITE,1);
    draw_text(18,118,"ALG:",BB_WHITE,1);
    draw_text(18,136,"FMUS:",BB_WHITE,1);
    draw_text(18,154,"ENC:",BB_WHITE,1);
    draw_text(18,180,"HOLD OCT-+OCT+",BB_YELLOW,1);
    draw_text(30,196,"3S USB RESCUE",BB_YELLOW,1);
    draw_text(12,218,"DX7 INIT + DRAIN GUARD",BB_DIM,1);
    lcd_sync();
}

static void dec4(char out[5], uint32_t v)
{
    if (v > 9999u) v = 9999u;
    out[0]=(char)('0'+(v/1000u)%10u);
    out[1]=(char)('0'+(v/100u)%10u);
    out[2]=(char)('0'+(v/10u)%10u);
    out[3]=(char)('0'+v%10u);
    out[4]=0;
}

static void show_live(uint32_t last_enc, int32_t last_dir)
{
    char n[3], a[3], t[5], e[5] = {'0',' ','0','1',0};
    if (bb_last_key < 27u) dec2(n, 53u + bb_last_key);
    else { n[0]='-'; n[1]='-'; n[2]=0; }
    dec2(a, (uint32_t)BB_DX7_INIT_VOICE[134] + 1u);
    dec4(t,bb_fm_peak_us);
    e[0]=(char)('0'+(last_enc%7u));
    e[2]=last_dir < 0 ? '-' : (last_dir > 0 ? '+' : '0');
    lcd_fill(90,94,132,78,BB_BLACK);
    draw_text(96,100,n,bb_last_key < 27u ? BB_GREEN : BB_WHITE,1);
    draw_text(96,118,a,BB_GREEN,1);
    draw_text(96,136,t,bb_fm_peak_us < BB_AUDIO_HALF_US ? BB_CYAN : BB_RED,1);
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
    uint32_t last_draw=fm1_ticks(), last_adc=0, last_notes=0xFFFFFFFFu, last_peak=0,
             last_key=0xFFFFFFFFu, last_enc=0, both_start=0, lcd_drain_start_half=0;
    uint8_t ui_pending=0, voice_was_active=0, lcd_drain_pending=0;
    int32_t last_dir=0;
    for (;;) {
        uint32_t e, now, both, notes;
        service_update();
        bb_audio_service();
        fm1_input_scan();
        bb_audio_service();
        now=fm1_ticks();
        notes=fm1_in.notes & 0x07FFFFFFu;
        bb_fm_from_keys(notes);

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

        /* Beta 3.1 LCD drain guard.

           The msfa INIT VOICE release is so fast that the carrier can become
           inactive while the last audible half-buffer is still queued in ALNK0.
           Beta 3 allowed the LCD redraw immediately at that point. lcd_sync()
           can then block foreground audio servicing long enough to replay/stall
           the just-finished buffer, producing the hardware-observed release pop.

           When the final carrier envelope becomes inactive, defer ALL live LCD
           work until two additional hardware halves have been serviced. That
           guarantees both ping-pong halves have been replaced with silence before
           any blocking display DMA is allowed. This changes no msfa phase, envelope
           or operator math; it only moves the display update into a proven-silent
           window. */
        {
            uint8_t active = bb_fm_voice_active();
            uint8_t want_draw = (uint8_t)(
                notes != last_notes || bb_fm_peak_us != last_peak ||
                bb_last_key != last_key ||
                (!notes && (uint32_t)(now-last_draw) >= 250u*1000u*FM1_TICKS_PER_US));

            if (active) {
                voice_was_active = 1u;
                lcd_drain_pending = 0u;
            } else if (voice_was_active) {
                voice_was_active = 0u;
                lcd_drain_pending = 1u;
                lcd_drain_start_half = bb_audio_halves;
                ui_pending = 1u;
            }

            if (want_draw && (active || lcd_drain_pending))
                ui_pending = 1u;

            if (lcd_drain_pending && bb_lcd_drain_ready(lcd_drain_start_half))
                lcd_drain_pending = 0u;

            if (!active && !lcd_drain_pending && (want_draw || ui_pending)) {
                show_live(last_enc,last_dir);
                last_draw=now;
                last_notes=notes;
                last_peak=bb_fm_peak_us;
                last_key=bb_last_key;
                last_dir=0;
                ui_pending=0;
            }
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

    /* Draw the static screen before DMA starts; subsequent redraws stay sparse
       so the foreground msfa render has maximum timing margin. */
    show_normal();
    show_live(0,0);
    fm1_adc_init();
    bb_master_q12 = 0;            /* silence until the first real MASTER reading */
    bb_prev_notes = 0;
    bb_fm_peak_us = 0;
    bb_last_key = 0xFFu;
    bb_audio_init();
    normal_loop();
}
