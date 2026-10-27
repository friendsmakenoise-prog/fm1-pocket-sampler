"""Exact reversible 785 Lean50 -> 787 compact BBP2-only firmware source edit."""
import hashlib
OLD_MAIN_SHA='d32561cce12e1022ac81f7a3b1137a3d0a837b1e18ba500dc4e904bd234b6ba3'
OLD_ANCHOR='/* FM-1_785 compact RAM-safe journal seam; hardware adapter not linked. */\n#include "bbn_persistence_bridge.c"'
NEW_ANCHOR='/* FM-1_787 Stage T: compact BBP2 SAVE/LOAD; VM unassigned. */\n#define BBP2_EMBEDDED_MINIMAL 1\n#include "bbp2_compact.c"\n#include "bbt_persistence_bridge.c"'
NEW_MARKER='BB787 BBP2 COMPACT SAVE LOAD WIRED NO PHYSICAL STORAGE 787'
PRODUCT='FM-1_787'
def sha(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def patch_main(s):
 if sha(s)!=OLD_MAIN_SHA or s.count(OLD_ANCHOR)!=1:raise ValueError('STOP: exact FM785 source/anchor changed')
 if 'bb785_load_or_restore(notes)' not in s or 'bb785_save_after_snapshot()' not in s:raise ValueError('STOP: HOME hooks missing')
 return s.replace(OLD_ANCHOR,NEW_ANCHOR,1)
def shadow_main(s):
 if s.count(NEW_ANCHOR)!=1:raise ValueError('STOP: new compact anchor missing')
 out=s.replace(NEW_ANCHOR,OLD_ANCHOR,1)
 if sha(out)!=OLD_MAIN_SHA:raise ValueError('STOP: Stage T not reversible')
 return out
