/* FM-1_785 compact, fail-closed HOME SAVE bridge.
 * This firmware cannot persist projects, because NOR ownership is unproved.
 * The complete journal engine remains separately compiled/tested on the host,
 * and is NOT linked into this performance image while no device IO exists.
 * Linking thousands of dead journal instructions would waste the 16-KiB
 * application reserve and provides no feature when callbacks are NULL.
 */
#ifndef BBN_FLASH_REGION_OWNERSHIP_VERIFIED
#define BBN_FLASH_REGION_OWNERSHIP_VERIFIED 0
#endif
#if BBN_FLASH_REGION_OWNERSHIP_VERIFIED
#error "FM-1_785 does not authorise embedded flash writes: verify ownership and supply a separately reviewed device IO adapter"
#endif
static const char BB785_PERSISTENCE_MARKER[] __attribute__((used)) =
    "BB785 PERSISTENCE BRIDGE SAFE RAM 785";
/* Prove lack of write path: there is NO IO vtable and NO NOR access here.
 * RAM SAVE/LOAD stays entirely in the inherited, working Stage D handler. */
static void bb785_save_after_snapshot(void)
{
    /* bb71_take_snapshot() was called immediately before this hook. */
}
static void bb785_load_or_restore(uint32_t notes)
{
    bb71_restore_snapshot(notes);
}
