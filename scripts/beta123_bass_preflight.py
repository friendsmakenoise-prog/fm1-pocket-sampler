#!/usr/bin/env python3
"""Independent read-only preflight for FINAL FM812 DX7+Bass NOR candidate.

Does not compile or package anything. Opens and authenticates the existing
FM812 candidate after beta123_fm812_with_bass.py --package-review-only.
No USB, no firmware uploader, no device access.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=Path('hardware/ac791n/build/beta123_dx7_bass_nor')
PARENT=Path('hardware/ac791n/build/stagebk9_factory_free/FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc')
FILE='BBOY_Beta_1_2_3_FM-1_812_DX7_BASS_NOR_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
REPORT='Beta123_Bass_Review_Report.json'
PARENT_SHA='6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
FM811_APP='2e2a2e640163d476ce96179182ba095a39f4b0b7f5468989e131eb2bf0a140d3'
MARK=b'B123-FM812-DX7-BASS-NOR-ONLY-BBS1-VALIDATED'

def need(ok,what):
    if not ok:raise ValueError('STOP FM812 dual-bank preflight: '+what)

def sha(data):return hashlib.sha256(data).hexdigest()

def check(root=ROOT):
    root=Path(root).resolve()
    sys.path.insert(0,str(root/'scripts'))
    import stageaz_fwsc as fw
    import stagebe_package as be
    out=root/OUTPUT
    paths=(root/PARENT,out/FILE,out/REPORT,out/'StageBK9_FM808_APP_LINK_ONLY.bin',
           out/'BBOY_Beta_1_2_3_FM812_DX7_BASS_NOR_ONLY_SOURCE_ONLY.c',
           out/'Beta123_BK11B_DX7_BASS_VALIDATOR.c')
    for p in paths:
        need(p.is_file() and not p.is_symlink(),'missing/symlinked: '+str(p))
    original=paths[0].read_bytes()
    candidate=paths[1].read_bytes()
    manifest=json.loads(paths[2].read_text())
    linked=paths[3].read_bytes()
    source=paths[4].read_bytes()
    validator=paths[5].read_bytes()
    need(sha(original)==PARENT_SHA,'FM808 manufacturer wrapper different')
    need(manifest.get('status')=='REAL JIELI DX7+BASS NOR FWSC REVIEW CANDIDATE' and
         manifest.get('identity')=='FM-1_812' and
         manifest.get('device_access') is False and
         manifest.get('flash_approved') is False,'manifest status/safety mismatch')
    need(manifest.get('parent_fm811_app_sha256')==FM811_APP and
         manifest.get('parent_fm811_source_sha256')==
             '65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917',
         'wrong confirmed FM811 parent')
    count=manifest.get('linked_app_bytes')
    need(type(count) is int and 0<count<346992 and
         manifest.get('app_bytes_recovered')==346992-count and
         manifest.get('ram_remaining',0)>=3072 and
         manifest.get('new_nor_sectors_allocated')==0,
         'unexpected linked resource geometry or memory margin')
    need(manifest.get('generated_source_sha256')==sha(source) and
         manifest.get('generated_bk11_validator_sha256')==sha(validator) and
         manifest.get('linked_app_sha256')==sha(linked) and len(linked)==count,
         'source, bank validator or linked app fingerprint mismatch')
    need(manifest.get('fwsc_sha256')==sha(candidate),'FWSC bytes mismatched manifest')
    need(linked.count(MARK)==1 and
         linked.count(b'FM-1_994')==2 and
         b'B123-DX7-NOR-ONLY-NO-ROM-FALLBACK-FM812' in linked,
         'FM812 distinct NOR-only Bass/DX7 markers absent')
    old_logical,old_parts=fw.parse(original,'FM-1_808')
    new_logical,new_parts=fw.parse(candidate,'FM-1_812')
    old=fw.decrypt_flash(old_parts[0]['raw'])
    new=fw.decrypt_flash(new_parts[0]['raw'])
    need(len(candidate)==len(original) and len(new)==len(old),
         'encrypted firmware package geometry changed')
    need([p['raw'] for p in new_parts[1:]]==[p['raw'] for p in old_parts[1:]],
         'nonflash UFW member changed')
    need(old[:0x4000]==new[:0x4000] and old[be.CFG:]==new[be.CFG:],
         'bootloader, CFG, VM or NOR tail changed')
    a=be.section_rows(old);b=be.section_rows(new)
    need(a.keys()==b.keys(),'JLFS entries changed')
    for k in a:
        for field in ('name','offset','length','attr'):
            need(a[k][field]==b[k][field],
                 'changed JLFS metadata '+k+'.'+field)
    need(b['vm']['offset']==0x93000 and b['vm']['length']==0x56000,
         'OEM VM reservation changed')
    need(fw.crc(new[be.APP:be.APP+be.APP_LEN])==b['app']['data_crc'] and
         fw.crc(new[0x4020:be.CFG+be.CFG_LEN])==b['area']['data_crc'],
         'packaged application JLFS CRCs failed')
    need(new[be.APP:be.APP+count]==linked.replace(b'FM-1_994',b'FM-1_812'),
         'packaged app does not match native linked app')
    need(new[be.APP+count:be.APP+be.APP_LEN]==b'\xff'*(be.APP_LEN-count),
         'non-FF bytes in reserved app tail')
    print('PASS FM812 DX7+BASS PREFLIGHT — READ ONLY')
    print('App FM811:',346992,'FM812:',count,'recovered:',346992-count)
    print('RAM free:',manifest['ram_remaining'])
    print('FM812 SHA-256:',sha(candidate))
    print('Vendor boot/CFG/VM and nonflash members unchanged')
    print('NO FLASH APPROVAL — FM811 backup and BBS1 Companion needed')
    return manifest

if __name__=='__main__':
    try:check()
    except (OSError,RuntimeError,ValueError,KeyError) as exc:
        print('STOP FM812 dual-bank preflight:',exc,file=sys.stderr)
        raise SystemExit(1)
