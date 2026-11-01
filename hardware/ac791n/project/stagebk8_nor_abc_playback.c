/* SPDX-License-Identifier: GPL-3.0-only
 * Stage BK8 / FM-1_807. Three-slot read-only NOR/plain-XIP sample router.
 * The user has physically proved the BK5 Sample A read path on FM-1_806.
 * B/C share that exact header/CRC/raw-XIP acceptance contract.
 * No normal-audio HAL reads, no runtime NOR writes, no sample allocations.
 * Original authentic FM793 factory A/B/C retained for controlled fallback.
 * If absent/invalid, the corresponding slot still plays its factory audio.
 * The FM805 write-once BBX2 provisioning service is untouched; changes to
 * active samples are not hot-swaps and require a complete power cycle.
 */
#define BK8_BASE 0x000A0000u
#define BK8_STRIDE (19u*4096u)
#define BK8_HEADER 1024u
#define BK8_SIZE 76800u
#define BK8_CRC_A 0xD807B786u /* pinned prepared custom A, previously heard */
#define BK8_N_SLOTS 3u
static const char bk8_marker[] __attribute__((used)) =
    "STAGEBK8-FM807-XIP-ABC-HAL-MATCH";
static volatile uint8_t bk8_slot_ready[BK8_N_SLOTS];

static uint32_t bk8_read32(const volatile uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8u) |
           ((uint32_t)p[2]<<16u) | ((uint32_t)p[3]<<24u);
}
static uint32_t bk8_crc32_xip(const volatile uint8_t *p,uint32_t count)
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
static uint8_t bk8_raw_xip_match(uint32_t slot,uint32_t off)
{
    uint8_t raw[32];uint32_t i,flags;int rc;
    const volatile uint8_t *mapped;
    uint32_t base=BK8_BASE+slot*BK8_STRIDE;
    if(slot>=BK8_N_SLOTS || off<base || off+32u>base+BK8_HEADER+BK8_SIZE)
        return 0u;
    flags=irq_save();rc=FL_FAR(fl_read_ram)(off,raw,32u);irq_restore(flags);
    if(rc)return 0u;
    mapped=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
    for(i=0u;i<32u;i++)if(raw[i]!=mapped[i])return 0u;
    return 1u;
}
static uint8_t bk8_validate_at_boot(uint32_t slot)
{
    uint32_t base,off,crc,expected;
    const volatile uint8_t *h,*audio;
    if(!flash_ok || slot>=BK8_N_SLOTS)return 0u;
    base=BK8_BASE+slot*BK8_STRIDE;
    off=base+BK8_HEADER;
    if(!bk8_raw_xip_match(slot,base))return 0u;
    h=(const volatile uint8_t *)(uintptr_t)FM1_XIP(base);
    if(h[0]!='B'||h[1]!='B'||h[2]!='F'||h[3]!='1'||
       bk8_read32(h+4)!=1u || bk8_read32(h+8)!=slot ||
       bk8_read32(h+12)!=14400u || bk8_read32(h+16)!=BK8_SIZE)
        return 0u;
    if(bk8_crc32_xip(h+4,20u)!=bk8_read32(h+24))return 0u;
    expected=bk8_read32(h+20);
    /* Keep Sample A's already-heard, cryptographically witnessed identity.
       B and C have CRC from their committed header, permitting custom WAV
       conversions prepared in Companion later, not fixed demo-only CRCs. */
    if(slot==0u && expected!=BK8_CRC_A)return 0u;
    if(!bk8_raw_xip_match(slot,off) ||
       !bk8_raw_xip_match(slot,off+0x8000u) ||
       !bk8_raw_xip_match(slot,off+0x12000u) ||
       !bk8_raw_xip_match(slot,off+BK8_SIZE-32u))return 0u;
    audio=(const volatile uint8_t *)(uintptr_t)FM1_XIP(off);
    crc=bk8_crc32_xip(audio,BK8_SIZE);
    return (uint8_t)(crc==expected);
}
static void bk8_check_slots_before_audio(void)
{
    uint32_t i;
    for(i=0u;i<BK8_N_SLOTS;i++) {
        bk8_slot_ready[i]=bk8_validate_at_boot(i);
        fm1_wdt_feed();
    }
}
