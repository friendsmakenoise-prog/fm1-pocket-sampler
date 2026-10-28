"""FM-1_788: exact reversible FM-1_785->FM-1_787->FM-1_788 source seam.
SLOOP HAL (pinned GPL-3 dependency) remains OTA-only; project writes LOCKED.
"""
import hashlib
import beta899_staget_controls as parent
PRODUCT='FM-1_788'
NEW_MARKER=parent.NEW_MARKER
STORAGE_MARKER='BB788 TWO SLOT PROJECT STORE DRY LOCK 788'
LEGACY_FLASH_GATE='#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'
STAGEU_FLASH_GATE='#define FL_RANGE_OK(off, n) (FL_IN((off), (n), 0x000E0000u, 0x000E5000u) || FL_IN((off), (n), 0x000A0000u, 0x000A4000u))'
NEW_ANCHOR='''/* FM-1_788 Stage U: BBP2 + two-slot sector journal, physical writes LOCKED. */
#define BBP2_EMBEDDED_MINIMAL 1
#include "bbp2_compact.c"
#include "bbu_sector_journal.c"
#include "bbu_flash_adapter.c"
#include "bbt_persistence_bridge.c"'''
def sha(s):return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()
def patch_main(s):
    t=parent.patch_main(s)
    if t.count(parent.NEW_ANCHOR)!=1:raise ValueError('STOP: Stage T anchor unexpected')
    if t.count(LEGACY_FLASH_GATE)!=1:raise ValueError('STOP: inherited OTA-only physical write permission gate changed')
    if t.count('if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u)')!=1 or t.count('if (!FL_IN(off, n, 0x000E0000u, 0x000E5000u)')!=1:
        raise ValueError('STOP: inherited OTA wrapper boundaries changed')
    # Stage U is WRITE-LOCKED. Do not expand the HAL's OTA-only permission.
    # The historical Stage 7.2.1 build requires its exact write guard, and
    # inactive project callbacks need no project-sector erase/program rights.
    if STAGEU_FLASH_GATE in t:raise ValueError('STOP: unapproved project flash write window')
    return t.replace(parent.NEW_ANCHOR,NEW_ANCHOR,1)
def shadow_main(s):
    if (s.count(NEW_ANCHOR)!=1 or s.count(LEGACY_FLASH_GATE)!=1 or
        STAGEU_FLASH_GATE in s):
        raise ValueError('STOP: Stage U anchor/OTA-only HAL boundary unexpected')
    if (s.count('if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u)')!=1 or
        s.count('if (!FL_IN(off, n, 0x000E0000u, 0x000E5000u)')!=1):
        raise ValueError('STOP: original OTA wrapper changed')
    t=s.replace(NEW_ANCHOR,parent.NEW_ANCHOR,1)
    return parent.shadow_main(t)
