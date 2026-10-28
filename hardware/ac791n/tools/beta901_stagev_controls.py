"""FM-1_789 Stage V: reversible 785 -> Stage U -> experimental storage source.

Do NOT change original SLOOP OTA FL_RANGE_OK; project-only RAM functions
are supplied by bbu_flash_adapter.c. This is a candidate, not flash approval.
"""
import beta900_stageu_controls as parent
PRODUCT='FM-1_789'
NEW_MARKER=parent.NEW_MARKER
STORAGE_MARKER='BB789 EXPERIMENTAL VM PROJECT WRITE WINDOW A0000-A4000 789'
LEGACY_FLASH_GATE=parent.LEGACY_FLASH_GATE
STAGEU_FLASH_GATE=parent.STAGEU_FLASH_GATE
OLD_ANCHOR=parent.NEW_ANCHOR
NEW_ANCHOR=OLD_ANCHOR.replace(
 'FM-1_788 Stage U: BBP2 + two-slot sector journal, physical writes LOCKED.',
 'FM-1_789 Stage V: BBP2 + isolated experimental project NOR driver.')
PROTOTYPE='static void bb785_save_after_snapshot(void);'
SAVE_CALL='bb71_take_snapshot(notes);bb785_save_after_snapshot();'
OLD_LABEL='bb71_status==5u?"SNAPSHOT FULL":"RAM SAVE / LOAD"'
NEW_LABEL='bb71_status==5u?"SNAPSHOT FULL":(bb71_status==6u?"FLASH SAVED":(bb71_status==7u?"FLASH FAILED":(bb71_status==8u?"FLASH LOADED":"RAM SAVE / LOAD")))'
sha=parent.sha

def patch_main(s):
 t=parent.patch_main(s)
 if (t.count(OLD_ANCHOR)!=1 or t.count(OLD_LABEL)!=1 or
     t.count(PROTOTYPE)!=1 or t.count(SAVE_CALL)!=1):
  raise ValueError('STOP: Stage V expects exactly one Stage U include and HOME footer')
 t=(t.replace(OLD_ANCHOR,NEW_ANCHOR,1).replace(OLD_LABEL,NEW_LABEL,1)
      .replace(PROTOTYPE,PROTOTYPE+'\nstatic void bb789_align_generation_before_save(void);',1)
      .replace(SAVE_CALL,'bb789_align_generation_before_save();bb71_take_snapshot(notes);if(bb71_status==1u)bb785_save_after_snapshot();',1))
 if t.count(LEGACY_FLASH_GATE)!=1 or STAGEU_FLASH_GATE in t:
  raise ValueError('STOP: original OTA-only flash protection changed')
 return t

def shadow_main(s):
 if (s.count(NEW_ANCHOR)!=1 or s.count(NEW_LABEL)!=1 or
     s.count('static void bb789_align_generation_before_save(void);')!=1 or
     s.count('bb789_align_generation_before_save();bb71_take_snapshot(notes);if(bb71_status==1u)bb785_save_after_snapshot();')!=1):
  raise ValueError('STOP: Stage V source not exactly reversible')
 t=(s.replace(NEW_ANCHOR,OLD_ANCHOR,1).replace(NEW_LABEL,OLD_LABEL,1)
      .replace('\nstatic void bb789_align_generation_before_save(void);','',1)
      .replace('bb789_align_generation_before_save();bb71_take_snapshot(notes);if(bb71_status==1u)bb785_save_after_snapshot();',SAVE_CALL,1))
 return parent.shadow_main(t)
