#!/usr/bin/env python3
"""Stage AL: read-only, targeted Sloop/OEM/B-Boy storage-boundary source trace.

Reads local text and a pinned review ZIP as *data*. Does not compile/run code in
those inputs, use USB/MIDI/network, invoke updaters, or write device flash.
Only the explicit --out report path is written. A report is never write approval.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import re
import sys
import zipfile

PINNED_FWSC_SHA = 'df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
PINNED_FWSC_NAME = 'FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
SECTOR = 4096
OEM_VM = (0x93000, 0xE9000)
SLOOP_SAMPLES = (0xA0000, 0xDC000)
SLOOP_PRESETS = (0xDC000, 0xE0000)
BBU_JOURNAL = (0xA0000, 0xA4000)
APP_IMAGE = (0x00000, 0x93000)
PATTERN = re.compile(r'(?i)(?:0x0*(?:a0000|a4000|dc000|e0000|dbfff|93000|e9000|97000|9efff)|\b(?:FL_RANGE_OK|FL_IN|fl_erase4k_ram|fl_prog_ram|ota_fread|flash_ok|write_approved|bbu_save|bbu_device_write|vm_|VM|btif|usr|PRCT|key_mac|SFC|JLFS)\b|flash.{0,24}(?:eras|writ|map|sector|partition|range|offset)|(?:sample|preset|updat|ota).{0,24}(?:flash|sector|offset|slot|range|eras|writ))')
FIRMWARE_ROOT = Path('hardware/ac791n/.deps/sloop-fm1/firmware')
TARGETS = [
    ('SLOOP_SAMPLE_DRIVER', FIRMWARE_ROOT/'src/eng_sample.c', 42),
    ('SLOOP_STORAGE_DRIVER', FIRMWARE_ROOT/'src/storage.c', 52),
    ('SLOOP_FLASH_HAL', FIRMWARE_ROOT/'hal/fm1_flash.h', 75),
]
SOURCE_EXTS = {'.c','.h','.s','.S','.ld','.lds','.sh','.mk','.ini','.cfg','.txt','.py'}
MAX_FILE = 2_000_000
MAX_SCAN = 350
MAX_TOTAL = 9_000_000


def sha256(b): return hashlib.sha256(b).hexdigest()
def ov(a,b): return max(0,min(a[1],b[1])-max(a[0],b[0]))
def rng(a): return f'0x{a[0]:05X}..0x{a[1]-1:05X}'
def guard(ok,msg):
    if not ok: raise ValueError('STOP: '+msg)


def internal_controls():
    checks = {
       '4KiB sector arithmetic': SECTOR == 4096,
       'Sample window is exactly 240KiB': SLOOP_SAMPLES[1]-SLOOP_SAMPLES[0] == 245760,
       'Preset window is exactly 16KiB': SLOOP_PRESETS[1]-SLOOP_PRESETS[0] == 16384,
       'Sloop sample window entirely inside VM': ov(OEM_VM,SLOOP_SAMPLES) == 245760,
       'Sloop preset window entirely inside VM': ov(OEM_VM,SLOOP_PRESETS) == 16384,
       'Journal collides with Sloop sample slots': ov(BBU_JOURNAL,SLOOP_SAMPLES) == 16384,
       'Journal entirely inside VM': ov(BBU_JOURNAL,OEM_VM) == 16384,
       'App firmware and VM do not overlap': ov(APP_IMAGE,OEM_VM) == 0,
       'Intersections are commutative': ov(BBU_JOURNAL,SLOOP_SAMPLES)==ov(SLOOP_SAMPLES,BBU_JOURNAL),
       'Overlap of contiguous disjoint ranges is zero': ov(APP_IMAGE,SLOOP_SAMPLES)==0,
    }
    guard(all(checks.values()),'geometry control failure')
    return checks


def safe_text(path,repo):
    path = repo / path
    if not path.is_file(): return None
    resolved = path.resolve()
    guard(resolved.is_relative_to(repo.resolve()),'source path escaped repository root')
    guard(path.stat().st_size <= MAX_FILE,'source file unexpectedly large: '+str(path))
    return path.read_bytes()


def excerpt(lines, limit):
    # Use context near every matching line, merging adjacent contexts. No random keyword spam.
    matches = [i for i,line in enumerate(lines) if PATTERN.search(line)]
    chosen = set()
    for hit in matches[:limit]:
        chosen.update(range(max(0,hit-2),min(len(lines),hit+3)))
    out=[]
    last=-2
    for i in sorted(chosen):
        if i>last+1: out.append('    ...')
        out.append(f'    {i+1:5}: {lines[i][:240]}')
        last=i
    return matches,out


def verify_bundle(path):
    guard(path.is_file(),'Beta905 ZIP not found')
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        guard(len(set(names))==len(names),'duplicate archive member')
        guard(not any(Path(n).is_absolute() or '..' in Path(n).parts for n in names),'unsafe archive member')
        guard(z.testzip() is None,'ZIP CRC failed')
        guard(PINNED_FWSC_NAME in names,'missing FM-1_793 review image')
        fw=z.read(PINNED_FWSC_NAME)
        guard(sha256(fw)==PINNED_FWSC_SHA,'bundle FWSC hash mismatch')
        needed=('bbu_flash_adapter.c','bbu_sector_journal.c','bbu_sector_journal.h','bbt_persistence_bridge.c')
        for name in needed: guard(name in names,'missing '+name)
        bundled={n: z.read(n) for n in needed}
    return len(fw), bundled


def scan_firmware(repo):
    root=repo/FIRMWARE_ROOT
    if not root.is_dir(): return [], 0, 'missing local Sloop dependency firmware directory'
    files=[]
    for root_dir in ('hal','src','include','lib'):
        folder=root/root_dir
        if not folder.exists():continue
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.suffix in SOURCE_EXTS:
                files.append(path)
    guard(len(files)<=MAX_SCAN,f'scan exceeded {MAX_SCAN} source files; narrow dependency')
    total=0
    found=[]
    for p in files:
        if p.stat().st_size > MAX_FILE: continue
        b=p.read_bytes(); total+=len(b)
        guard(total <= MAX_TOTAL,f'scan exceeded {MAX_TOTAL} bytes')
        text=b.decode('utf-8',errors='replace')
        hits=[(i+1,line.strip()[:160]) for i,line in enumerate(text.splitlines()) if PATTERN.search(line)]
        # Discovery only, file names + counts, no claim of actual functionality.
        if hits: found.append((p.relative_to(repo).as_posix(),len(hits),hits[:3]))
    return found,len(files),'ok'


def audit(repo,bundle):
    controls=internal_controls()
    fwbytes, bund=verify_bundle(bundle)
    out=['STAGE AL — TARGETED STORAGE IMPLEMENTATION / FLASH-BOUNDARY TRACE',
         'RESULT: EVIDENCE COLLECTED (NOT WRITE AUTHORITY)',
         'APPROVAL: HOLD / NO FM-1_793 FLASHING / NO USER-AUDIO OR JOURNAL NOR WRITES',
         '',f'Pinned FWSC: {PINNED_FWSC_SHA}; bytes: {fwbytes}',
         f'Geometry unit: {SECTOR} bytes; internal checks: {len(controls)}/{len(controls)} PASS',
         '', 'THREE-WAY OVERLAP — SOURCE DESIGN CONFLICT, NOT FREE SPACE',
         f'  Final FM-1_793 OEM descriptor: VM {rng(OEM_VM)}',
         f'  Sloop-eng_sample candidate: samples {rng(SLOOP_SAMPLES)} (240KiB)',
         f'  Sloop-storage candidate: presets {rng(SLOOP_PRESETS)} (16KiB)',
         f'  B-Boy experimental journal: {rng(BBU_JOURNAL)} (16KiB)',
         f'  Sample/VM intersection: {ov(OEM_VM,SLOOP_SAMPLES):,} bytes',
         f'  Preset/VM intersection: {ov(OEM_VM,SLOOP_PRESETS):,} bytes',
         f'  Journal/sample intersection: {ov(BBU_JOURNAL,SLOOP_SAMPLES):,} bytes',
         '  IMPORTANT: Sloop source layout and final stock JLFS descriptor are DIFFERENT',
         '  allocation assumptions. Neither a code comment nor observed FF authorises writes.',
         '', 'PINNED BETA905 BUNDLED WRITE/JOURNAL IMPLEMENTATION',]
    for name,b in bund.items():
        lines=b.decode('utf-8',errors='replace').splitlines()
        hits,view=excerpt(lines,18)
        out += [f'\n  {name} — SHA256 {sha256(b)}; {len(lines)} lines; {len(hits)} matching lines']
        out += view if view else ['    no targeted matches']
    out += ['','LOCAL SLOOP IMPLEMENTATION — EXACT HIGH-PRIORITY SOURCE FILES']
    missing=[]
    for tag,rel,limit in TARGETS:
        b=safe_text(rel,repo)
        if b is None:
            missing.append(rel.as_posix())
            out.append(f'\n  {tag} / {rel.as_posix()}: MISSING — unable to evaluate');continue
        lines=b.decode('utf-8',errors='replace').splitlines()
        hits,view=excerpt(lines,limit)
        out += [f'\n  {tag} / {rel.as_posix()}',f'  SHA256 {sha256(b)}; {len(lines)} lines; {len(hits)} matching lines']
        out += view if view else ['    no targeted matches']
    found,scanned,scanstate=scan_firmware(repo)
    out += ['',f'LOCAL DEPENDENCY DISCOVERY: {scanstate}; inspected {scanned} source paths; {len(found)} with patterns',
            '  File count is not a proof of update preservation or flash ownership.']
    for path,count,leads in sorted(found,key=lambda x: (-x[1],x[0]))[:40]:
        out.append(f'  {path}: {count} matches, leads '+', '.join(f'{line}' for line,_ in leads))
    out += ['',f'CRITICAL LOCAL SOURCE FILES: {len(TARGETS)-len(missing)}/{len(TARGETS)} available; '+('INCOMPLETE' if missing else 'COMPLETE FOR THIS TARGETED TRACE'),
            'INTERPRETATION AND NEXT GATE',
            '  1. The OEM VM descriptor remains a hard reservation in the audited image.',
            '  2. The Sloop sample/preset allocation is not authorised by that descriptor.',
            '  3. The Beta905 adapter still must be disabled/removed before approval; merely',
            '     changing flags in the host report does not make the compiled image safe.',
            '  4. Extract and manually trace OTA updater erase/preserve rules and flash HAL',
            '     reachable write paths before discussing an independently owned pool.',
            '  5. If no owned writable space exists, evaluate linker/app-layout redesign',
            '     with sector-aligned audio + updater and CRC implications, host-only first.',
            '  6. Source excerpts, even if complete, cannot prove what stock updater or',
            '     actual hardware does. Physical read-back and controlled recovery remain gates.',
            f'  High-priority local files missing: {len(missing)}',]
    out += ['    '+p for p in missing]
    out.append('VERDICT: HOLD — NO FLASHING / NO SAMPLE OR PROJECT FLASH WRITES.')
    return '\n'.join(out)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--bundle',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    try: report=audit(a.repo.resolve(),a.bundle.resolve())
    except Exception as exc:
        report='STAGE AL — TARGETED STORAGE TRACE\nRESULT: STOP / INCOMPLETE\n'+str(exc)+'\nAPPROVAL: HOLD\n'
        rc=2
    else: rc=0
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(report,encoding='utf-8')
    print(report.splitlines()[0]); print(report.splitlines()[1]); print('Report: '+str(a.out))
    return rc

if __name__=='__main__':sys.exit(main())
