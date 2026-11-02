/* SPDX-License-Identifier: GPL-3.0-only
 * BK11H: FM808 DX7 bank adapter, exactly one active XIP image, stock ROM
 * fallback handled in existing bb54_voice_data().
 *
 * Integration rule: 8KiB must be available for immutable memory-mapped NOR;
 * use the existing BK11B SHA256/CRC/map verifier at boot, not in the audio ISR.
 * NEVER erase or program NOR here. Do not probe manufacturer VM on a guess.
 *
 * Ownership decision is deliberately locked until region ownership, updater
 * retention, recovery/backup, and companion transfer are independently proven.
 * 0xD9000-0xDBFFF lies inside Sloop USR3 and is EXPLICITLY EXCLUDED.
 */
#include "bk11h_nor_bank.h"

#define BK11H_STORAGE_OWNERSHIP_APPROVED 0u
#define BK11H_PHYSICAL_BANK_BASE 0u
#if BK11H_STORAGE_OWNERSHIP_APPROVED != 0u
#error "BK11H: independent NOR ownership and updater-retention audit required before activating physical XIP"
#endif
#if BK11H_PHYSICAL_BANK_BASE != 0u
#error "BK11H: no NOR address may be assigned in this review-only integration"
#endif

static bk11b_bank bk11h_selected;
/* No setter is compiled into this firmware: this pointer remains NULL.
 * Volatile lookup retains the real read-only NOR mount call in the linked
 * application for a future separately audited ownership-enabled revision. */
static const bk11h_readonly_nor * volatile bk11h_boot_candidate=0;

void bk11h_clear(void)
{
    bk11h_selected.valid=0u;
    bk11h_selected.image=0;
    bk11h_selected.id_map=0;
    bk11h_selected.voices=0;
}
int bk11h_mount_image(const uint8_t *image,size_t bytes,int ownership_approved)
{
    bk11b_bank candidate;
    /* A failed mount cannot leave an old selected bank active. */
    bk11h_clear();
    if(!ownership_approved || !image || bytes!=BK11B_IMAGE_BYTES)
        return -1;
    if(bk11b_bank_validate(image,bytes,&candidate)!=0)
        return -1;
    bk11h_selected=candidate;
    return 0;
}
/* Reject known owned regions even when a future caller asserts permission.
 * A future address also needs an independent positive ownership decision.
 * These exclusions are not a claim that the other sectors are safe. */
static int bk11h_valid_bounds(uint32_t base,uint32_t end)
{
    /* CRITICAL: no physical NOR range is approved. A caller-supplied
     * ownership_certified flag cannot establish storage ownership. The
     * previously permissive blacklist accepted OEM/Sloop-owned regions. */
#if defined(BK11H_HOST_ONLY_MOCK) && BK11H_HOST_ONLY_MOCK == 1
    /* Synthetic address outside the FM-1 1MiB address space. This branch
     * is compiled in standalone tests only, never in production firmware. */
    return base==0x30000000u && end==base+BK11B_IMAGE_BYTES;
#else
    (void)base;(void)end;
    return 0;
#endif
}
static int bk11h_spot_match(const bk11h_readonly_nor *flash,uint32_t offset)
{
    uint8_t b[32];unsigned i;
    if(flash->read(flash->context,flash->base+offset,b,32u)!=0)return 0;
    for(i=0u;i<32u;i++)
        if(b[i]!=flash->mapped_image[offset+i])return 0;
    return 1;
}
int bk11h_mount_nor(const bk11h_readonly_nor *flash)
{
    bk11h_clear();
    if(!flash || flash->ownership_certified!=1 || !flash->read ||
       !flash->mapped_image || !bk11h_valid_bounds(flash->base,flash->end_exclusive))
        return -1;
    /* Probe several physical offsets before trusting the mapped 8KiB bytes.
     * The caller must ensure XIP config and the raw reader are operational.
     * Verification is boot-only and the mapped image is immutable afterward. */
    if(!bk11h_spot_match(flash,0u) ||
       !bk11h_spot_match(flash,4096u) ||
       !bk11h_spot_match(flash,8160u))return -1;
    return bk11h_mount_image(flash->mapped_image,BK11B_IMAGE_BYTES,1);
}
int bk11h_active(void)
{
    return bk11h_selected.valid==1u;
}
int bk11h_decode_voice(unsigned preset_id,uint8_t out[BK11B_VCED_BYTES])
{
    if(!bk11h_active() || !out)return 0;
    return bk11b_bank_decode(&bk11h_selected,preset_id,out)==0;
}
/* This boot entry point is wired into the FM808 startup, ahead of audio init.
 * On shipped review source it NEVER reads physical NOR, because no owner
 * certified address exists. Separate host tests exercise real bank mount
 * + 50-voice decoding from an immutable memory-mapped mock image. */
void bk11h_prepare_before_audio(void)
{
    const bk11h_readonly_nor *candidate;
    bk11h_clear();
    candidate=bk11h_boot_candidate;
    if(candidate)(void)bk11h_mount_nor(candidate);
    /* No setter/physical address exists in this build, so candidate is NULL.
     * Future approved adapter must provide plain-XIP and raw-read callbacks,
     * quiescent boot timing, and external ownership/retention approval. */
}
