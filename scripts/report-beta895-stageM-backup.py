#!/usr/bin/env python3
"""Offline verification of a Stage M FM-1_784 full-flash USB diagnostic backup.

HOST FILES ONLY; no MIDI/USB/device access, erase, programming, or FWSC generation.
Never uploads or embeds raw flash. A matching pair of files alone cannot prove
that two distinct physical reads occurred; trust the Stage M host read log.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[1]
SIZE = 0x100000
SECTOR = 4096
FW_SHA = 'b7b5e4f3f7f9b21365729b8ade053349ec2ba5a5c3acbd35fcd942258fd3a03a'
BACKUP = Path.home() / 'Documents/FM1 B-Boy/Full Flash Backup'
FW_DEFAULT = ROOT / 'hardware/ac791n/build/FM1_BBoy_Beta895_FM-1_784_DIAGNOSTIC_REVIEW_ONLY.fwsc'
REPORT = ROOT / 'hardware/ac791n/build/Beta895_StageM_Flash_Verification.txt'
REGIONS = (
    ('boot/recovery head', 0x00000, 0x04000),
    ('packaged firmware area', 0x04000, 0x93000),
    ('factory-settings risk; no writes', 0x93000, 0x97000),
    ('manufacturer VM beginning', 0x97000, 0x99000),
    ('VM candidate; no writes', 0x99000, 0x9d000),
    ('remaining manufacturer VM', 0x9d000, 0xe0000),
    ('existing OTA-only grant', 0xe0000, 0xe5000),
    ('manufacturer VM/settings', 0xe5000, 0xed000),
    ('manufacturer reserved tail', 0xed000, 0x100000),
)
class Stop(ValueError): pass

def digest(blob:bytes)->str:return hashlib.sha256(blob).hexdigest()

def read_image(path:Path)->bytes:
    if path.is_symlink():raise Stop('STOP: backup symlink not permitted: '+str(path))
    try: metadata=path.stat()
    except FileNotFoundError:raise Stop('STOP: missing backup file: '+str(path))
    if not stat.S_ISREG(metadata.st_mode):raise Stop('STOP: not a regular file: '+str(path))
    if metadata.st_size!=SIZE:raise Stop('STOP: expected exactly 1,048,576 bytes: '+str(path))
    with path.open('rb') as f: data=f.read(SIZE+1)
    if len(data)!=SIZE:raise Stop('STOP: incomplete/changed backup: '+str(path))
    return data

def verified_pair(first:Path,second:Path)->bytes:
    if first.resolve()==second.resolve():raise Stop('STOP: two different files required')
    a=read_image(first);b=read_image(second)
    if a!=b:raise Stop('STOP: backup files differ; do not attempt storage changes')
    return a

def pinned_firmware_flash(fw:Path)->bytes|None:
    if not fw.exists():return None
    if fw.is_symlink() or not fw.is_file():raise Stop('STOP: packaged firmware path unsafe')
    blob=fw.read_bytes()
    if digest(blob)!=FW_SHA:raise Stop('STOP: FM-1_784 FWSC does not match audited SHA')
    parser=ROOT/'hardware/ac791n/tools/beta71_fwsc_format.py'
    if not parser.is_file() or parser.is_symlink():raise Stop('STOP: trusted FWSC parser missing')
    spec=importlib.util.spec_from_file_location('beta895_readonly_fwsc_parser', parser)
    if spec is None or spec.loader is None:raise Stop('STOP: FWSC parser unavailable')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    mod.BASELINE_ID='FM-1_784'
    try: entries,_,_,app=mod.parse(mod.unwrap(blob))
    except Exception as exc:raise Stop('STOP: FM-1_784 FWSC decode failed: '+str(exc))
    if app.count(b'FM-1_784')!=2 or len(entries['flash.bin']['data'])!=0x93000:
        raise Stop('STOP: reviewed FWSC application/image geometry mismatch')
    return entries['flash.bin']['data']

def analyse(data:bytes,reference:bytes|None=None)->str:
    if len(data)!=SIZE:raise Stop('STOP: not a complete full-flash image')
    lines=['FM-1 B-BOY STAGE M / FM-1_784 — VERIFIED FULL-FLASH READ SUMMARY',
           '='*74,'OFFLINE HOST FILES ONLY. NO USB, MIDI, FLASH WRITES, RESTORE OR ERASE.',
           'Local files MATCH at 1,048,576 bytes; device read independence depends on host log.',
           'FLASH SHA256: '+digest(data),'',
           'NON-ERASED REGIONS (counts only; no source/device/sample bytes disclosed)']
    for label,start,end in REGIONS:
        part=data[start:end];nonff=len(part)-part.count(255)
        sectors=sum(1 for o in range(start,end,SECTOR) if data[o:o+SECTOR]!=b'\xff'*SECTOR)
        lines.append(f'{label}: 0x{start:05X}..0x{end:05X}, {nonff:,} non-FF bytes; {sectors}/{(end-start)//SECTOR} occupied 4KiB sectors')
    lines.append('')
    if reference is None:
        lines.append('FM-1_784 package comparison: NOT RUN (matching audited FWSC absent).')
    else:
        if len(reference)!=0x93000:raise Stop('STOP: packaged firmware flash geometry incorrect')
        changed=[f'0x{o:05X}' for o in range(0x4000,0x93000,SECTOR) if data[o:o+SECTOR]!=reference[o:o+SECTOR]]
        head_match=data[:0x4000]==reference[:0x4000]
        lines.append(f'Pinned FM-1_784 FWSC SHA256: {FW_SHA}')
        lines.append('Packaged firmware sector differences: '+str(len(changed))+'/143')
        lines.append('Boot head matches package: '+('YES' if head_match else 'NO; do not modify boot contents'))
        if changed:lines.append('CAUTION: firmware areas differ from audited FM-1_784 package; inspect before relying on dump.')
        else:lines.append('Packaged firmware area: exact match to audited FM-1_784.')
    lines += ['', 'STORAGE SAFETY DECISION: NO WRITES AUTHORIZED',
              '0x93000..0x97000 may hold factory settings, even if entirely FF.',
              '0x99000..0x9D000 is in manufacturer VM; occupancy does not establish ownership.',
              'No stock-updater erase/retention proof, migration policy or power-cut validation.',
              'Keep both raw backups PRIVATE on the Mac; upload ONLY this text report.',
              'Do not restore or erase using this report.']
    return '\n'.join(lines)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--first',type=Path,default=BACKUP/'flash-read-1.bin')
    p.add_argument('--second',type=Path,default=BACKUP/'flash-read-2.bin')
    p.add_argument('--firmware',type=Path,default=FW_DEFAULT)
    p.add_argument('--out',type=Path,default=REPORT)
    a=p.parse_args()
    try:
        image=verified_pair(a.first.expanduser(),a.second.expanduser())
        fw=pinned_firmware_flash(a.firmware.expanduser())
        result=analyse(image,fw)
        dst=a.out.expanduser()
        if dst.is_symlink():raise Stop('STOP: report output is a symlink')
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_text(result,encoding='utf-8')
    except (Stop,OSError) as error:raise SystemExit(str(error))
    print(result)
    print('UPLOAD TEXT REPORT ONLY:',dst)
if __name__=='__main__':main()
