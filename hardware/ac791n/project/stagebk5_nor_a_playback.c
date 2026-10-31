/* SPDX-License-Identifier: GPL-3.0-only
 * STAGE BK5 — FM-1_806 A-first physical NOR playback trial.
 * Included immediately BEFORE bbah_rom_phrases by stagebk5_first_audio.py.
 *
 * Only the factory A/B/C phrase playback router is affected. No erase,
 * program, USB protocol, sequencer or project-save logic is changed.
 * The first power-on with new firmware validates the actual committed BBF1
 * record and the plain-XIP mapping before allowing the raw XIP bytes into
 * the existing sample interpolation/chop/preview engine. Slot B and C are
 * always factory sources. If missing/invalid A, factory A remains audible.
 *
 * The existing Sloop fm1_flash.h supplies FM1_XIP / fl_plain_window_init
 * and fl_read_ram; raw flash reads here occur ONLY before audio starts.
 */
#define BK5_A_BASE 0x000A0000u
#define BK5_A_PAYLOAD (BK5_A_BASE + 1024u)
#define BK5_A_SIZE 76800u
#define BK5_A_LAST (BK5_A_PAYLOAD + BK5_A_SIZE - 32u)
#define BK5_A_PIN_CRC 0xD807B786u /* Stage BI+BJ witnessed Sample A */
static const char bk5_marker[] __attribute__((used)) =
  "STAGEBK5-FM806-XIP-A-HAL-MATCH";
static volatile uint8_t bk5_a_ready;

static uint32_t bk5_read32(const volatile uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static uint32_t bk5_crc32_xip(const volatile uint8_t *p, uint32_t size)
{
    uint32_t crc=~0u, i; unsigned j;
    for (i=0; i<size; ++i) {
        crc ^= p[i];
        for(j=0u;j<8u;++j)
            crc=(crc>>1)^((0u-(crc&1u))&0xEDB88320u);
        if ((i&2047u)==2047u) fm1_wdt_feed();
    }
    return ~crc;
}
/* Raw HAL and CPU XIP must agree on nonadjacent pages. The HAL changes SFC
 * ownership only with interrupts disabled and finishes before audio starts. */
static int bk5_raw_xip_match(uint32_t flash_off)
{
    uint8_t raw[32];
    const volatile uint8_t *mapped;
    uint32_t irq, i; int rc;
    if (flash_off < BK5_A_BASE || flash_off > BK5_A_LAST ||
        flash_off+32u > BK5_A_PAYLOAD+BK5_A_SIZE) return 0;
    irq=irq_save();
    rc=FL_FAR(fl_read_ram)(flash_off,raw,32u);
    irq_restore(irq);
    if(rc) return 0;
    mapped=(const volatile uint8_t *)(uintptr_t)FM1_XIP(flash_off);
    for(i=0u;i<32u;i++) if(raw[i]!=mapped[i]) return 0;
    return 1;
}
static uint8_t bk5_a_validate_at_boot(void)
{
    const volatile uint8_t *h=(const volatile uint8_t *)(uintptr_t)FM1_XIP(BK5_A_BASE);
    const volatile uint8_t *audio=(const volatile uint8_t *)(uintptr_t)FM1_XIP(BK5_A_PAYLOAD);
    uint32_t crc;
    if (!flash_ok) return 0u;
    if (!bk5_raw_xip_match(BK5_A_BASE)) return 0u;
    if(h[0]!='B'||h[1]!='B'||h[2]!='F'||h[3]!='1'||
       bk5_read32(h+4)!=1u||bk5_read32(h+8)!=0u||
       bk5_read32(h+12)!=14400u||bk5_read32(h+16)!=BK5_A_SIZE)
        return 0u;
    if(bk5_crc32_xip(h+4,20u)!=bk5_read32(h+24)) return 0u;
    if(bk5_read32(h+20)!=BK5_A_PIN_CRC) return 0u;
    if (!bk5_raw_xip_match(BK5_A_PAYLOAD) ||
        !bk5_raw_xip_match(BK5_A_PAYLOAD+0x8000u) ||
        !bk5_raw_xip_match(BK5_A_PAYLOAD+0x12000u) ||
        !bk5_raw_xip_match(BK5_A_LAST)) return 0u;
    crc=bk5_crc32_xip(audio,BK5_A_SIZE);
    return (uint8_t)(crc==BK5_A_PIN_CRC);
}
