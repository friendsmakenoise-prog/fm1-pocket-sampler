/* FM813/Beta124 read-only packaged BBD1 drum-bank bridge.
 *
 * Deliberately uses the EXISTING JLFS app.bin image, at fixed aligned
 * 0x5A000..0x91FFF (56 sectors). This is NOT an independent flash region.
 * Do not write to this region from application code: changing a drum also
 * changes app.bin JLFS CRC16 and may make the FM-1 unbootable.
 *
 * This is an experimental read-only boot mount. Every invalid/missing bank
 * retains the original 16 ROM drums exactly. No USB, NOR write, erase,
 * firmware patcher, project format or sequencer lane change.
 */
#ifndef B124_READONLY_APP_DRUM_BRIDGE
#define B124_READONLY_APP_DRUM_BRIDGE 1
#endif
#if B124_READONLY_APP_DRUM_BRIDGE != 1
#error "B124 app-tail bank must remain read-only"
#endif
#include "beta124_drum_image.c"

#define B124_DRUM_NOR_START 0x0005A000u
#define B124_DRUM_NOR_END 0x00092000u
#if B124_BYTES != 229376u
#error "B124 exact app-tail drum geometry changed"
#endif
#if B124_DRUM_NOR_START + B124_BYTES != B124_DRUM_NOR_END
#error "B124 bank would leave assigned app tail"
#endif

static const char b124_drum_bridge_marker[] __attribute__((used)) =
    "B124-FM813-DRUM-APP-TAIL-READONLY-ROM-FALLBACK";
static volatile uint8_t b124_drum_bank_active;

/* Physical NOR and CPU-mapped XIP must agree before trusting any image.
 * Use the same RAM-resident flash-reading pattern as Stage BK9: the driver
 * disables/restores XIP and is never called during audio rendering. */
static uint8_t b124_drum_raw_xip_match(uint32_t off)
{
    uint32_t i,irq;
    uint8_t raw[32];
    int rc;
    const volatile uint8_t *xip;
    if(off<B124_DRUM_NOR_START ||
       off+32u>B124_DRUM_NOR_END || (off&31u)!=0u)
        return 0u;
    irq=irq_save();
    rc=FL_FAR(fl_read_ram)(off,raw,32u);
    irq_restore(irq);
    if(rc!=0)return 0u;
    xip=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
    for(i=0u;i<32u;i++)if(raw[i]!=xip[i])return 0u;
    return 1u;
}

/* Called on startup after flash_ok and BK9 validation, BEFORE DMA audio.
 * No note, sample or sequence is activated during the bank mount. */
static void b124_drum_boot_mount(void)
{
    b124_drum_image image;
    const uint8_t *ptr;
    uint32_t i;
    b124_drum_bank_active=0u;
    if(!flash_ok)return;
    if(!b124_drum_raw_xip_match(B124_DRUM_NOR_START) ||
       !b124_drum_raw_xip_match(B124_DRUM_NOR_START+B124_SECTOR) ||
       !b124_drum_raw_xip_match(B124_DRUM_NOR_START+B124_BYTES-32u))
        return;
    ptr=(const uint8_t *)(uintptr_t)FM1_XIP(B124_DRUM_NOR_START);
    if(b124_drum_validate(ptr,B124_BYTES,&image)!=0 || !image.valid)
        return;
    /* The data pointers and sample lengths become mutable only at boot.
     * Existing key->voice map, fixed RATES, patterns, effects, tunings,
     * mutes and project structures retain their original identity. */
    for(i=0u;i<B124_PADS;i++) {
        BB_SAMPLE_DATA[i]=image.slot[i].data;
        BB_SAMPLE_LENGTH[i]=image.slot[i].length;
    }
    b124_drum_bank_active=1u;
}
