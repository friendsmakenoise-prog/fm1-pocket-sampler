#!/usr/bin/env python3
"""B-BOY Beta 1.1.0: FM-1_811 integrated A/B/C swap + DX7 REVIEW ONLY.

Uses the exact Beta 1.0.1 source builder and audited FM808 firmware parent.
No hardware access, no OTA, no external upgrader invocation, no flash approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PIN_FM808 = '6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PIN_BASE_SOURCE = 'b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
OLD = 'FM-1_808'
NEW = 'FM-1_811'
BASE = Path('hardware/ac791n/build/stagebk9_factory_free')
LINK = Path('hardware/ac791n/build/beta101_recovery')
DEST = Path('hardware/ac791n/build/beta110_fm811_review')
SOURCE = 'BBOY_Beta_1_0_1_FM811_SOURCE_ONLY.c'
APP = 'StageBK9_FM808_APP_LINK_ONLY.bin'
PARENT = 'FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
NAME = 'BBOY_Beta_1_1_0_FM-1_811_ABC_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
MARKERS = (
    b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',
    b'STAGEAZ803-ABC-REHEARSAL',
    b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000',
    b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED',
    b'BK11K-DX7-D9000-DB000-PHYSICAL-BBOY-ONLY-REVIEW',
)

class Stop(RuntimeError):
    pass

def need(ok, reason):
    if not ok:
        raise Stop(reason)

def sha(x):
    return hashlib.sha256(x).hexdigest()

def read(root, rel):
    p = root / rel
    need(p.is_file() and not p.is_symlink(), 'missing or symlinked input ' + str(p))
    return p.read_bytes()

def link_gate(root):
    sys.path.insert(0, str(root / 'scripts'))
    import beta101_firmware_link as b101
    b101.build(root, True)  # Generates the linked app from exact pinned parent.
    source = read(root, LINK / SOURCE)
    compiled = read(root, LINK / APP)
    elf = read(root, LINK / 'StageBK9_FM808_REVIEW_ONLY.elf')
    need(source.count(b'#include "beta101_abc_swap_service.c"') == 1 and
         b'#include "beta100_abc_swap_service.c"' not in source,
         'Beta 1.0.1 occupied sample/interrupt recovery service not selected')
    need(source.count(b'#include "bk11k_firmware_service.c"') == 1 and
         source.count(b'bk11k_boot_mount();') == 1 and
         source.count(b'bk11j_usb_service()') == 1,
         'DX7 NOR reader/USB missing from integrated source')
    need(source.count(b'stagebi_usb_service() && !bbx_receipt_service()') == 1,
         'A/B/C, BBX1 or OTA dispatcher changed')
    sample_service = read(root, Path('hardware/ac791n/project/beta101_abc_swap_service.c'))
    recovery = read(root, Path('hardware/ac791n/project/beta101_abc_recovery.c'))
    need(b'B101_BEGIN_RECOVER' in sample_service and
         b'B100_BEGIN_REPLACE_ANYWAY' in sample_service and
         b'state==B101_INTERRUPTED' in sample_service and
         b'beta101_erase_and_mark' in recovery,
         'occupied sample or marked recovery gate not present')
    need(b'BB420_SOURCE_' not in source, 'permanent A/B/C sample arrays reappeared')
    need(compiled[:4] == bytes.fromhex('04818000') and len(compiled) % 4 == 0,
         'linked JieLi app entry/alignment changed')
    need(compiled.count(b'FM-1_994') == 2,
         'linked app identity placeholders changed')
    for marker in MARKERS:
        need(compiled.count(marker) == 1, 'linked service marker missing or duplicate: ' + repr(marker))
    need(b'BK11F-CUSTOM-DX7-ROM-REVIEW-ONLY' not in compiled,
         'obsolete fixed custom DX7 bank reintroduced')
    need(len(compiled) <= 581564-8192, 'linked app exceeds safe 8KiB application reserve')
    return compiled, {
        'linked_source_sha256':sha(source), 'linked_app_sha256':sha(compiled),
        'linked_elf_sha256':sha(elf), 'linked_app_bytes':len(compiled)}

def make(root,parent,linked,*,fixture=False):
 """Pure packaging function. fixture=True is IN-MEMORY unit testing only."""
 sys.path.insert(0,str(root/'scripts'))
 import stageaz_fwsc as fw
 import stagebe_package as be
 need(sha(parent)==PIN_FM808,'FM808 firmware parent bytes do not match known-good hash')
 logical,parts=fw.parse(parent,OLD)
 plain=fw.decrypt_flash(parts[0]['raw'])
 rows=be.section_rows(plain)
 for label,value in [('area',be.AREA_LEN),('app',be.APP_LEN)]:
  need(rows[label]['length']==value,'JLFS file length changed '+label)
 need(rows['app']['offset']==be.APP-0x4000 and
      rows['cfg']['offset']==be.CFG-0x4000 and
      rows['cfg']['length']==be.CFG_LEN,'app or CFG geometry moved')
 need(rows['vm']['offset']==0x93000 and rows['vm']['length']==0x56000,
      'manufacturer VM reservation changed')
 need(len(linked)%4==0 and linked[:4]==bytes.fromhex('04818000'),
      'application entry or alignment changed')
 need(len(linked)<=be.APP_LEN-8192,'insufficient 8KiB tail margin')
 need(linked.count(b'FM-1_994')==2,'linked app must have exactly two original identity placeholders')
 if not fixture:
  for mark in MARKERS:need(linked.count(mark)==1,'linked firmware missing marker '+repr(mark))
  need(b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in linked,'legacy sample router linked')
 replaced=linked.replace(b'FM-1_994',NEW.encode())
 need(replaced.count(NEW.encode())==2 and b'FM-1_994' not in replaced,
      'identity replacement failed')
 app=replaced+b'\xff'*(be.APP_LEN-len(replaced))
 changed=bytearray(plain)
 changed[be.APP:be.APP+be.APP_LEN]=app
 fw.set_jlfs_crc(changed,0x4020,app)
 fw.set_jlfs_crc(changed,0x4000,changed[0x4020:be.CFG+be.CFG_LEN])
 newrows=be.section_rows(changed)
 for label in rows:
  for field in ('name','offset','length','attr'):
   need(rows[label][field]==newrows[label][field],
        f'JLFS metadata changed {label}.{field}')
 need(changed[:0x4000]==plain[:0x4000],'manufacturer bootloader changed')
 need(changed[be.CFG:]==plain[be.CFG:],'CFG, VM or tail image changed')
 allow={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
 need(all(i in allow or be.APP<=i<be.CFG
          for i,(old,new) in enumerate(zip(plain,changed)) if old!=new),
      'plaintext firmware changed outside app and JLFS CRCs')
 need(fw.crc(app)==newrows['app']['data_crc'],'JLFS app CRC mismatch')
 need(fw.crc(changed[0x4020:be.CFG+be.CFG_LEN])==newrows['area']['data_crc'],
      'JLFS app area CRC mismatch')
 result=fw.rewrap(parent,logical,fw.encrypt_flash(bytes(changed)),NEW)
 _,after=fw.parse(result,NEW)
 need(fw.decrypt_flash(after[0]['raw'])==bytes(changed),'encryption roundtrip mismatch')
 need([p['raw'] for p in after[1:]]==[p['raw'] for p in parts[1:]],
      'firmware non-flash UFW member changed')
 return result

def build(root):
    linked, details = link_gate(root)
    parent = read(root, BASE / PARENT)
    final = make(root, parent, linked)
    out = root / DEST
    need(not out.is_symlink(), 'symlinked candidate directory')
    out.mkdir(parents=True, exist_ok=True)
    target = out / NAME
    report_path = out / 'Beta110_FM811_Review_Report.json'
    need(not target.is_symlink() and not report_path.is_symlink(),
         'symlinked candidate output path')
    target.write_bytes(final)
    need(sha(target.read_bytes()) == sha(final), 'candidate output differs from verified data')
    report = {
        'stage': 'Beta 1.1.0',
        'result': 'REAL JIELI LINK + FM811 A/B/C AND DX7 REVIEW CANDIDATE',
        'identity': NEW, 'fwsc_sha256': sha(final),
        'parent_fm808_sha256': PIN_FM808,
        **details,
        'nor_dx7_candidate': '0xD9000..0xDAFFF (B-Boy-only; overlaps stock SLOOP USR3)',
        'abc_samples': '0xA0000..0xD8FFF',
        'bootloader_unchanged': True,
        'geometry_unchanged': True,
        'nonflash_ufw_members_unchanged': True,
        'external_updater_nor_retention_unproven': True,
        'one_copy_power_interruption_risk': True,
        'physical_installation_approved': False,
        'device_access': False,
        'firmware_flashed': False,
        'companion_dx7_upload_host_only_until_fm811_installed': True,
        'do_not_flash': True,
    }
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print('PASS Beta 1.1.0: real JieLi FM811 review candidate packaged')
    print('APP:', len(linked), 'bytes | FWSC SHA256:', report['fwsc_sha256'])
    print('REVIEW ONLY — DO NOT FLASH:', target)
    print('FM808 remains installed. No device access performed.')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-review-only', action='store_true')
    parser.add_argument('--repo', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        need(args.package_review_only, 'explicit --package-review-only flag required')
        build(args.repo.resolve())
        return 0
    except Exception as exc:
        print('STOP Beta 1.1.0:', exc, file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
