#!/usr/bin/env python3
"""Beta7.1 source inventory only; NEVER changes firmware source or flash data."""
import argparse
import hashlib
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[3]
DEFAULT=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
DEFAULT_REPORT=ROOT/'hardware/ac791n/build/Beta71_State_Inventory.txt'
# Conservative probes, not a declaration that all settings are saved.
CANDIDATES={
    'Core sequencer 5-track events':'bb430_seq_event',
    'Tempo':'bb430_bpm',
    'Sampler per-track state':'bb410_track_state',
    'Sequencer run state (DO NOT STORE)':'bb430_seq_running',
    'Chop playback heads (DO NOT STORE)':'bb_chop_current',
    'FX / mixer state (needs mapping)':'bb_mixer',
    'Synth patch state (needs mapping)':'bb_fm',
    'Later sequence layer (needs mapping)':'bb65_',
}
FLASH_GATE='#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'

def inventory(source:Path)->str:
    lines=['B-BOY BETA 7.1 — RAM SAVE FORMAT / HARDWARE SOURCE INVENTORY',
           '='*74,'','STATUS: OFFLINE INVENTORY ONLY — NO FWSC GENERATED',
           'NO FLASH READ, WRITE, ERASE OR SAVE HOOK WAS CHANGED','']
    if not source.is_file():
        return '\n'.join(lines+[f'SOURCE NOT PRESENT: {source}',
             'Do not infer that current installed firmware matches repo source.',
             'NEXT: capture actual generated source and exact current FM-1 firmware identity.',''])
    src=source.read_text(encoding='utf-8',errors='replace')
    lines += [f'Source: {source}',f'SHA256: {hashlib.sha256(source.read_bytes()).hexdigest()}',
              f'Source bytes: {len(src.encode())}',
              f'Original OTA-only flash write gate preserved in source: {FLASH_GATE in src}','']
    for label,symbol in CANDIDATES.items():
        count=len(re.findall(r'\b'+re.escape(symbol)+r'\b',src)) if not symbol.endswith('_') else src.count(symbol)
        lines.append(f'{label}: {symbol} — occurrences {count}; '+('PRESENT' if count else 'NOT FOUND'))
    ids=sorted(set(re.findall(r'FM-1_\d{3}',src)))
    lines += ['',f'Visible source product identities: {ids}',
              'NOTE: these are source markers, NOT proof of the version installed on the FM-1.',
              'WARNING: current Companion-generated ROM firmware may use later identity/bank.',
              'DO NOT compile a beta699 baseline and overwrite current samples as a save test.',
              'Physical capture integration remains GATED pending source-to-installed-image audit.',
              'Project format currently stores caller-supplied state sections in RAM only.','']
    return '\n'.join(lines)

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=DEFAULT)
    p.add_argument('--report',type=Path,default=DEFAULT_REPORT)
    a=p.parse_args();report=inventory(a.source)
    a.report.parent.mkdir(parents=True,exist_ok=True)
    a.report.write_text(report)
    print(report)
    print('Saved report:',a.report)
if __name__=='__main__':main()
