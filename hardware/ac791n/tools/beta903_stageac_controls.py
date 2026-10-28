"""FM-1_791 Stage AC reversible BBX1 receipt-only integration over FM-1_790.

Preserve the exact inherited Beta 7.2.1 project/OTA dispatch statement.  The
inherited linker gate deliberately checks it byte-for-byte; BBX1 is handled
by a separate outer condition, never by rewriting that legacy statement.
"""
import beta902_stagew_controls as w
from beta72_sync_controls import NEW as DISPATCH

PRODUCT = 'FM-1_791'
MARKER = 'BBX1RX791'
ANCHOR = '#include "bb71g_gap_read.c"\n#include "bb721_arp_bridge.c"'
INSERT = '#include "bb71g_gap_read.c"\n#include "bbx_receipt_service.c"\n#include "bb721_arp_bridge.c"'
# Keep DISPATCH exactly as beta72_sync_controls.NEW, including indentation.
DISPATCH_NEW = '    if (!bbx_receipt_service()) {\n' + DISPATCH + '\n    }'


def patch_790(t):
    if t.count(ANCHOR) != 1 or t.count(DISPATCH) != 1:
        raise ValueError('STOP: Stage AC USB service anchors missing or ambiguous')
    if INSERT in t or DISPATCH_NEW in t or 'if (!bbx_receipt_service())' in t:
        raise ValueError('STOP: duplicate Stage AC service')
    if t.count(w.LEGACY_FLASH_GATE) != 1 or w.STAGEU_FLASH_GATE in t:
        raise ValueError('STOP: Stage AC OTA-only protection changed')
    out = t.replace(ANCHOR, INSERT, 1).replace(DISPATCH, DISPATCH_NEW, 1)
    # Critical: original dispatch AND OTA guard must survive in real source.
    if out.count(DISPATCH) != 1 or out.count(w.LEGACY_FLASH_GATE) != 1:
        raise ValueError('STOP: inherited dispatch or OTA flash gate changed')
    return out


def reverse_790(t):
    if t.count(INSERT) != 1 or t.count(DISPATCH_NEW) != 1:
        raise ValueError('STOP: Stage AC reverse anchors missing')
    out = t.replace(INSERT, ANCHOR, 1).replace(DISPATCH_NEW, DISPATCH, 1)
    if out.count(DISPATCH) != 1 or out.count(w.LEGACY_FLASH_GATE) != 1:
        raise ValueError('STOP: Stage AC reverse gate changed')
    return out


def promote(s):
    return patch_790(w.promote(s))


def demote(s):
    return w.demote(reverse_790(s))
