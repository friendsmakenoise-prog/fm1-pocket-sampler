/* SPDX-License-Identifier: GPL-3.0-only
 * Stage BK9 / FM-1_808. Three-slot read-only NOR/plain-XIP sample router.
 * User confirmed FM-1_807 custom A/B/C, chopping, and SAVE/LOAD.
 * All slots share that exact header/CRC/raw-XIP acceptance contract.
 * No normal-audio HAL reads, no runtime NOR writes, no sample allocations.
 * There are NO embedded factory sample banks. Missing/invalid slots are
 * silent (G.711 mu-law 0xFF decodes to zero), never read unprovisioned XIP.
 * The FM805 write-once BBX2 provisioning service is untouched; changes to
 * active samples are not hot-swaps and require a complete power cycle.
 */
#define BK9_BASE 0x000A0000u
#define BK9_STRIDE (19u*4096u)
#define BK9_HEADER 1024u
#define BK9_SIZE 76800u
#define BK9_N_SLOTS 3u
static const char bk9_marker[] __attribute__((used)) =
    "STAGEBK9-FM808-FACTORY-FREE-ABC-NOR";
static volatile uint8_t bk9_slot_ready[BK9_N_SLOTS];

static uint32_t bk9_read32(const volatile uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8u) |
           ((uint32_t)p[2]<<16u) | ((uint32_t)p[3]<<24u);
}
static uint32_t bk9_crc32_xip(const volatile uint8_t *p,uint32_t count)
{
    uint32_t crc=~0u,i;unsigned j;
    for(i=0u;i<count;i++) {
        crc^=p[i];
        for(j=0u;j<8u;j++)crc=(crc>>1u)^((0u-(crc&1u))&0xEDB88320u);
        if((i&2047u)==2047u)fm1_wdt_feed();
    }
    return ~crc;
}
/* This runs only during boot, with DMA audio not started. SPI0/raw NOR
 * read temporarily disables XIP; the far RAM helper restores it before
 * we access CPU-mapped sample bytes. Never use this during audio rendering. */
static uint8_t bk9_raw_xip_match(uint32_t slot,uint32_t off)
{
    uint8_t raw[32];uint32_t i,flags;int rc;
    const volatile uint8_t *mapped;
    uint32_t base=BK9_BASE+slot*BK9_STRIDE;
    if(slot>=BK9_N_SLOTS || off<base || off+32u>base+BK9_HEADER+BK9_SIZE)
        return 0u;
    flags=irq_save();rc=FL_FAR(fl_read_ram)(off,raw,32u);irq_restore(flags);
    if(rc)return 0u;
    mapped=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
    for(i=0u;i<32u;i++)if(raw[i]!=mapped[i])return 0u;
    return 1u;
}
static uint8_t bk9_validate_at_boot(uint32_t slot)
{
    uint32_t base,off,crc,expected;
    const volatile uint8_t *h,*audio;
    if(!flash_ok || slot>=BK9_N_SLOTS)return 0u;
    base=BK9_BASE+slot*BK9_STRIDE;
    off=base+BK9_HEADER;
    if(!bk9_raw_xip_match(slot,base))return 0u;
    h=(const volatile uint8_t *)(uintptr_t)FM1_XIP(base);
    if(h[0]!='B'||h[1]!='B'||h[2]!='F'||h[3]!='1'||
       bk9_read32(h+4)!=1u || bk9_read32(h+8)!=slot ||
       bk9_read32(h+12)!=14400u || bk9_read32(h+16)!=BK9_SIZE)
        return 0u;
    if(bk9_crc32_xip(h+4,20u)!=bk9_read32(h+24))return 0u;
    expected=bk9_read32(h+20);
    /* Every slot trusts its fully validated committed header CRC.
       Removing the old A-only pinned CRC permits later A changes. */
    if(!bk9_raw_xip_match(slot,off) ||
       !bk9_raw_xip_match(slot,off+0x8000u) ||
       !bk9_raw_xip_match(slot,off+0x12000u) ||
       !bk9_raw_xip_match(slot,off+BK9_SIZE-32u))return 0u;
    audio=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
    crc=bk9_crc32_xip(audio,BK9_SIZE);
    return (uint8_t)(crc==expected);
}
static void bk9_check_slots_before_audio(void)
{
    uint32_t i;
    for(i=0u;i<BK9_N_SLOTS;i++) {
        bk9_slot_ready[i]=bk9_validate_at_boot(i);
        fm1_wdt_feed();
    }
}
