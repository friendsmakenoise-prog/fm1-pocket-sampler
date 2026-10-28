#!/usr/bin/env python3
"""Stage U FM788: inspect actual 785->788 source transformation without flashing.

Uses pinned FM785 main fixture; does not invoke Docker or connect to device.
"""
from pathlib import Path
import sys, zlib
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta899_staget_controls as st
import beta900_stageu_controls as u

def must(cond,msg):
    if not cond:raise SystemExit('STOP: '+msg)

raw=(ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib').read_bytes()
original=zlib.decompress(raw).decode('utf-8')
must(st.sha(original)==st.OLD_MAIN_SHA,'pinned FM785 fixture changed')
updated=u.patch_main(original)
must(u.shadow_main(updated)==original,'Stage U source edit not reversible')
must(updated.count(u.NEW_ANCHOR)==1 and updated.count(st.NEW_ANCHOR)==0,'new bridge not unique')
must(updated.count(u.LEGACY_FLASH_GATE)==1,'original OTA-only flash write gate lost')
must(u.STAGEU_FLASH_GATE not in updated,'unapproved project window in HAL')
must(updated.count('if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u)')==1,
     'OTA erase wrapper changed')
must(updated.count('if (!FL_IN(off, n, 0x000E0000u, 0x000E5000u)')==1,
     'OTA program wrapper changed')
# The older musical-sync validator requires a precise source write gate.
# Neither that legacy marker nor the OTA gate is altered by Stage U.
for before,after in ((u.LEGACY_FLASH_GATE,u.STAGEU_FLASH_GATE),
                     ('if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u)',
                      'if (!FL_IN(off, 0x1000u, 0x000A0000u, 0x000A4000u)')):
    modified=updated.replace(before,after,1)
    try:u.shadow_main(modified)
    except ValueError:pass
    else:raise SystemExit('STOP: unsafe write-gate mutation accepted')
try:u.patch_main(original.replace(u.LEGACY_FLASH_GATE,u.STAGEU_FLASH_GATE,1))
except ValueError:pass
else:raise SystemExit('STOP: unsafe modified parent gate accepted')
bridge=(ROOT/'hardware/ac791n/project/bbu_flash_adapter.c').read_text()
must('static volatile uint8_t bbu_write_enabled=0u' in bridge and
     '#if BBU_ENABLE_FLASH_WRITES' in bridge and
     '#error "STOP: Stage U is review-only' in bridge,
     'project hardware adapter write lock missing')
# The HAL itself remains OTA-only, and the project path is doubly locked.
must('if(!bbu_write_enabled||!flash_ok' in bridge,'project erase/program gate missing')
print('Stage U FM788: preserved inherited OTA source gate + wrapper, exact reversal,')
print('               locked sector adapter and unsafe-mutation refusals PASS')
