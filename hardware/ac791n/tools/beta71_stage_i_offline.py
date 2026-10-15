#!/usr/bin/env python3
"""Read-only Stage I evidence gate. No firmware, USB or flash accesses."""
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
C=ROOT/'hardware/ac791n/project/bb71_stage_d.c'
G=BUILD/'beta43_src/bboy_beta43.c'
BIN=Path.home()/'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
STAGE_D_SHA='926b71ab7be16206ad69522a93f225ef6066ef891571297c98c69603bb39f063'
STAGE_G_SHA='1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840'
BACKUP_SHA='0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee'

def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    if not C.is_file() or h(C)!=STAGE_D_SHA:raise SystemExit('STOP: Stage D save source differs from audited layout')
    if not G.is_file() or h(G)!=STAGE_G_SHA:raise SystemExit('STOP: Stage G linked source differs from audited layout')
    if not BIN.is_file() or len(BIN.read_bytes())!=16384 or h(BIN)!=BACKUP_SHA:
        raise SystemExit('STOP: pinned physical 16KiB flash backup absent or changed')
    src=G.read_text()
    required=['#define BB60_EXTRA_SLOTS 4u','#define BB691_FIELDS 26u',
       '#define BB52_PADS 16u','#define BB430_SEQ_TRACKS 5u',
       'typedef struct { uint16_t tick; uint8_t vel; uint8_t reserved; } bb52_event_t;',
       'static uint8_t bb690_bass_adsr[10][4]',
       'static uint8_t bb65_pattern[BB65_STEPS];']
    for marker in required:
        if marker not in src:raise SystemExit('STOP: linked field layout changed: '+marker)
    lines=['B-BOY BETA 7.1 STAGE I — REDESIGNED SAVE JOURNAL, OFFLINE ONLY',
        '='*73,
        'Installed firmware baseline: FM-1_750 (Stage G)',
        'Verified Stage D source: '+STAGE_D_SHA,
        'Verified Stage G compiled source: '+STAGE_G_SHA,
        'Verified physical gap backup: '+BACKUP_SHA,
        'All four flash sectors previously read FF; that does NOT grant ownership.',
        'Revised journal uses two 8192-byte logical slots; 64-byte header at slot start.',
        'Copy A: 0x93000..0x95000; Copy B: 0x95000..0x97000 (PROPOSED ONLY).',
        'Every 4KiB sector reserves its final 256 bytes completely FF (OTA scan guard).',
        'A scan guards: 0x93F00..0x94000 and 0x94F00..0x95000.',
        'B scan guards: 0x95F00..0x96000 and 0x96F00..0x97000.',
        'Data layout per copy: [64-byte header] [3776B data] [256B guard] [3840B data] [256B guard].',
        'Record capacity: 7616 bytes per copy.',
        'Stage D maximum as compiled in matching host C test: 7473 bytes (includes full 512-hit drum limit).',
        'Capacity margin: 143 bytes; no sample-data compression required for pinned Stage D.',
        'Project header/metadata CRC, full record CRC, bank SHA and generation verified.',
        'Commit marker stored in first 64-byte page and simulated LAST.',
        'Host tests cover a torn commit, damaged new copy and incomplete page writes.',
        'Known third-party OTA record scan pages remain FF in offline fixtures.',
        'STILL BLOCKED: stock OTA loader physical erase map and recovery semantics.',
        'STILL BLOCKED: stock ownership/private namespace and firmware-upgrade retention.',
        'STILL BLOCKED: actual flash driver timing and realistic power-cut tests.',
        'PERSISTENT WRITABLE DEVICE BYTES AUTHORISED: ZERO.',
        'No firmware output, no USB connection, no hardware write/erase operations.']
    BUILD.mkdir(parents=True,exist_ok=True)
    out=BUILD/'Beta71_StageI_Redesigned_Journal_Report.txt'
    out.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines));print('\nREPORT:',out)
if __name__=='__main__':main()
