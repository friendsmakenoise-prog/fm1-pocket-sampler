#!/usr/bin/env python3
"""FM-1 B-Boy Stage L: verify two PREEXISTING read-only 1MiB full-flash backups.

Host-files-only: no imports for MIDI, USB or device I/O; never flashes, erases,
connects to a device or generates a firmware candidate. Never uploads dump data.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'hardware/ac791n/build'
EXPECTED_783_FWSC_SHA = '7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3'
FLSIZE = 0x100000
SECTOR = 4096
DEFAULT_BACKUPS = Path.home() / 'Documents/FM1 B-Boy/Full Flash Backup'
REGIONS = (
    ('boot/recovery head',0x00000,0x04000),
    ('installed firmware',0x04000,0x93000),
    ('stock-settings collision',0x93000,0x97000),
    ('manufacturer VM beginning',0x97000,0x99000),
    ('MC-1-style candidate within VM',0x99000,0x9D000),
    ('remaining manufacturer VM',0x9D000,0xE0000),
    ('existing OTA-only write gate',0xE0000,0xE5000),
    ('manufacturer VM/BT settings',0xE5000,0xED000),
    ('manufacturer tail',0xED000,0x100000),
)

def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def require_regular_file(path: Path) -> None:
    if path.is_symlink():
        raise ValueError('STOP: symlink backup not accepted: '+str(path))
    mode = path.stat().st_mode
    if not stat.S_ISREG(mode):
        raise ValueError('STOP: backup is not a regular file: '+str(path))
    if path.stat().st_size != FLSIZE:
        raise ValueError(f'STOP: backup size {path.stat().st_size:,} is not 1,048,576: {path}')

def compare_backups(first: Path, second: Path) -> bytes:
    if first.resolve()==second.resolve():
        raise ValueError('STOP: need TWO distinct backup files from separate reads')
    require_regular_file(first)
    require_regular_file(second)
    a=first.read_bytes()
    b=second.read_bytes()
    if a!=b:
        raise ValueError('STOP: the two physical backups DIFFER: abort all storage decisions')
    return a

def analyse_flash(dump:bytes, firmware_flash:bytes|None=None) -> list[str]:
    if len(dump)!=FLSIZE:
        raise ValueError('STOP: full-flash dump must be exactly 1MiB')
    lines=[f'Full flash verified: {len(dump):,} bytes, SHA256 {sha(dump)}',
           'These bytes are historical evidence at the time of backup, not a write permission.',
           '', 'SECTOR REGION SUMMARY (no project/song/settings bytes exported)']
    for label, start, end in REGIONS:
        blob=dump[start:end]
        nonff=len(blob)-blob.count(0xff)
        occupied=sum(any(b!=255 for b in dump[s:s+SECTOR]) for s in range(start,end,SECTOR))
        lines.append(f'{label}: 0x{start:05X}..0x{end:05X}, '
                     f'{nonff:,} non-FF bytes, {occupied} occupied / {(end-start)//SECTOR} sectors')
    if firmware_flash is None:
        lines.append('FWSC installed-app comparison: NOT PERFORMED (verified 783 package unavailable).')
    else:
        if len(firmware_flash)!=0x93000:
            raise ValueError('STOP: firmware flash.bin is not 0x93000 bytes')
        diffs=sum(dump[p:p+SECTOR]!=firmware_flash[p:p+SECTOR] for p in range(0x4000,0x93000,SECTOR))
        lines.append(f'FM-1_783 packaged-app comparison: {diffs}/143 firmware sectors differ.')
        if diffs:
            lines.append('WARNING: live dump app bytes differ from exact pinned FM-1_783 package; '
                         'do NOT treat this backup as confirmation of installed 783.')
        else:
            lines.append('Firmware application range matches the pinned FM-1_783 package sector-for-sector.')
        if dump[:0x4000]!=firmware_flash[:0x4000]:
            lines.append('Boot head differs from packaged image; it MUST NOT be overwritten based on this report.')
    stock=dump[0x93000:0x97000]
    cand=dump[0x99000:0x9D000]
    lines.extend(['', 'SAFETY GATES',
                  '0x93000..0x97000: BLOCKED; potential stock-settings ownership even if all bytes FF.',
                  f'0x99000..0x9D000: {"ALL FF" if all(v==255 for v in cand) else "CONTAINS NON-FF DATA"}; '
                  'stock VM owns this address range; NOT available for writes.',
                  'Do not erase, relocate or modify VM based on occupancy alone.',
                  'Stock M-UPGRADE erase/retention guarantee: NOT ESTABLISHED.',
                  'FM-1_783 app flash writer grant: OTA-only; NOT EXPANDED.',
                  'NO flash writes, erases, firmware output, USB/MIDI or on-device access occurred.',
                  'DECISION: physical ownership and update safety still require separate approval.'])
    return lines

def get_fw_flash(root:Path, fwarg:Path|None) -> tuple[bytes|None,str]:
    fw = fwarg or root/'hardware/ac791n/build/FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
    if not fw.is_file():
        return None,'Pinned FM-1_783 package not found; sector comparison will be skipped.'
    if fw.is_symlink():
        raise ValueError('STOP: symlink FWSC not accepted')
    raw=fw.read_bytes()
    if sha(raw)!=EXPECTED_783_FWSC_SHA:
        raise ValueError('STOP: FM-1_783 firmware fingerprint mismatches audited hardware baseline')
    parser=root/'hardware/ac791n/tools/beta71_fwsc_format.py'
    if not parser.is_file():
        raise ValueError('STOP: pinned firmware parser not found in repository')
    spec=importlib.util.spec_from_file_location('bb894_fm1_parser', parser)
    if spec is None or spec.loader is None:
        raise ValueError('STOP: firmware parser cannot load')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.BASELINE_ID='FM-1_783'
    entries,reg,jlfs,app=mod.parse(mod.unwrap(raw))
    if len(app)!=0x8DFBC or len(entries['flash.bin']['data'])!=0x93000:
        raise ValueError('STOP: unexpected FM-1_783 firmware geometry')
    return entries['flash.bin']['data'], 'Pinned FM-1_783 FWSC validated: '+EXPECTED_783_FWSC_SHA

def report(root:Path, first:Path, second:Path, firmware:Path|None) -> str:
    lines=['FM-1 B-BOY BETA 8.9.4 — STAGE L VERIFIED FULL-FLASH BACKUP EVIDENCE',
           '='*73,
           'READ ONLY — HOST FILES ONLY. NEVER WRITES TO FM-1 OR FLASH.',
           'Do NOT upload full-flash backup files to ChatGPT; keep both copies offline.',
           'Known-working device baseline: FM-1_783 + Companion v0.14.30.', '']
    if not first.exists() and not second.exists():
        lines.extend(['STATUS: TWO FULL-FLASH BACKUP FILES NOT YET PROVIDED.',
                      'This is expected if you have not made a read-only ROM/recovery-mode backup.',
                      'A previous Stage G 16KiB gap backup is NOT a substitute.',
                      'Read the Stage L guide for a Windows/Linux read-only double-backup method,',
                      'or a separate RP2040 Transporter path. No device action has been performed.',
                      'RESULT: WAITING FOR VERIFIED DOUBLE BACKUP; FLASH WRITES STILL BLOCKED.'])
        return '\n'.join(lines)+'\n'
    if not first.is_file() or not second.is_file():
        raise ValueError('STOP: both read-only backup files must exist; will not inspect one alone')
    flash, note=get_fw_flash(root,firmware)
    lines.append(note)
    data=compare_backups(first,second)
    lines.extend(['Two independent full-flash read files: BYTE-IDENTICAL — PASS',
                  'Both files: 1,048,576 bytes — PASS',''])
    lines.extend(analyse_flash(data,flash))
    lines.append('RESULT: VERIFIED BACKUP EVIDENCE ONLY. NO WRITES AUTHORISED.')
    return '\n'.join(lines)+'\n'

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first',type=Path,default=DEFAULT_BACKUPS/'flash-read-1.bin')
    p.add_argument('--second',type=Path,default=DEFAULT_BACKUPS/'flash-read-2.bin')
    p.add_argument('--firmware',type=Path,help='optional pinned FM-1_783 FWSC path')
    p.add_argument('--out',type=Path,default=BUILD/'Beta894_FullFlash_Backup_Evidence.txt')
    a=p.parse_args(argv)
    try:
        body=report(ROOT,a.first.expanduser(),a.second.expanduser(),a.firmware)
    except (OSError,ValueError) as e:
        raise SystemExit(str(e))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(body,encoding='utf-8')
    print(body)
    print('READ-ONLY REPORT:',a.out)
if __name__=='__main__':main()
