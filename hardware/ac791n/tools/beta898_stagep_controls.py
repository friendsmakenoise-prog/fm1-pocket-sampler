"""Pinned FM-1_785 Lean50 -> FM-1_786 Stage P: embed journal source.

Source-only transformation: no FM synthesis, USB, boot or sample edits.
"""
from __future__ import annotations
import hashlib
OLD_MAIN_SHA='d32561cce12e1022ac81f7a3b1137a3d0a837b1e18ba500dc4e904bd234b6ba3'
OLD_FX_SHA='701df2e94e17b8433b5e76078f326bcba25ab07019e73341a99d88ff8645b366'
OLD_ANCHOR='/* FM-1_785 compact RAM-safe journal seam; hardware adapter not linked. */\n#include "bbn_persistence_bridge.c"'
NEW_ANCHOR='/* FM-1_786 Stage P: complete linked BBJ2 journal; physical NOR unassigned. */\n#include "bbn_journal.c"\n#include "bbn_persistence_bridge.c"'
NEW_MARKER='BB786 TWO-COPY JOURNAL ENGINE LINKED NO FLASH WRITES 786'
PRODUCT='FM-1_786'

def sha(b):
    if isinstance(b,str):b=b.encode()
    return hashlib.sha256(b).hexdigest()

def require(condition,message):
    if not condition:raise ValueError('STOP: Stage P '+message)

def patch_main(source):
    require(sha(source)==OLD_MAIN_SHA,'unrecognised FM-1_785 Lean50 source')
    require(source.count(OLD_ANCHOR)==1,'old bridge include ambiguous')
    require('bb785_load_or_restore(notes)' in source and
            'bb785_save_after_snapshot()' in source,
            'HOME gesture hooks missing')
    result=source.replace(OLD_ANCHOR,NEW_ANCHOR,1)
    require(shadow_main(result)==source,'source reversibility failure')
    return result

def shadow_main(source):
    require(source.count(NEW_ANCHOR)==1,'Stage P include missing/duplicated')
    result=source.replace(NEW_ANCHOR,OLD_ANCHOR,1)
    require(sha(result)==OLD_MAIN_SHA,'not exactly auditable FM-1_785 source')
    return result
