"""FM-1_790 Stage W: exact reversible LOAD status addition over FM-1_789.
Only the source HOME footer changes; the project bridge is compiled separately.
"""
import beta901_stagev_controls as parent
PRODUCT='FM-1_790'
STORAGE_MARKER=parent.STORAGE_MARKER
NEW_MARKER=parent.NEW_MARKER
LEGACY_FLASH_GATE=parent.LEGACY_FLASH_GATE
STAGEU_FLASH_GATE=parent.STAGEU_FLASH_GATE
OLD_LABEL=parent.NEW_LABEL
NEW_LABEL=OLD_LABEL.replace(
    'bb71_status==8u?"FLASH LOADED":"RAM SAVE / LOAD"',
    'bb71_status==8u?"FLASH LOADED":(bb71_status==9u?"LOAD FAILED":"RAM SAVE / LOAD")')
if NEW_LABEL==OLD_LABEL:raise RuntimeError('STOP: Stage W footer replacement malformed')

def promote(s):
    if s.count(OLD_LABEL)!=1 or 'bb789_align_generation_before_save();bb71_take_snapshot(notes);if(bb71_status==1u)bb785_save_after_snapshot();' not in s:
        raise ValueError('STOP: Stage W expected exact inherited HOME SAVE/LOAD')
    if s.count(LEGACY_FLASH_GATE)!=1 or STAGEU_FLASH_GATE in s:
        raise ValueError('STOP: OTA-only write gate changed')
    return s.replace(OLD_LABEL,NEW_LABEL,1)

def demote(s):
    if s.count(NEW_LABEL)!=1 or s.count(LEGACY_FLASH_GATE)!=1 or STAGEU_FLASH_GATE in s:
        raise ValueError('STOP: Stage W exact reverse proof failed')
    return s.replace(NEW_LABEL,OLD_LABEL,1)
