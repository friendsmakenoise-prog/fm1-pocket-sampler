#!/usr/bin/env python3
"""Independent, READ-ONLY FM812 firmware release preflight.

Reopen FWSC, independently verify identity, linked app, SHA and JLFS layout;
compare the original pinned FM808 bootloader/config/VM and non-flash members.
NO firmware creation, no MIDI, no updater, no device writes.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'hardware/ac791n/build/beta123_dx7_nor_only'
PARENT = ROOT/'hardware/ac791n/build/stagebk9_factory_free/FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
CANDIDATE = OUT/'BBOY_Beta_1_2_3_FM-1_812_DX7_NOR_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
REPORT = OUT/'Beta123_Review_Report.json'
PIN_808 = '6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PIN_811_APP = '2e2a2e640163d476ce96179182ba095a39f4b0b7f5468989e131eb2bf0a140d3'
MARK = b'B123-DX7-NOR-ONLY-NO-ROM-FALLBACK-FM812'


def need(cond, msg):
    if not cond:
        raise ValueError('STOP FM812 preflight: '+msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(root=ROOT):
    root = Path(root).resolve()
    sys.path.insert(0,str(root/'scripts'))
    import stageaz_fwsc as fw
    import stagebe_package as be
    out = root/'hardware/ac791n/build/beta123_dx7_nor_only'
    report_path = out/'Beta123_Review_Report.json'
    release = out/CANDIDATE.name
    parent_path = root/'hardware/ac791n/build/stagebk9_factory_free'/PARENT.name
    for p in (report_path, release, parent_path):
        need(p.is_file() and not p.is_symlink(), 'missing or symlinked '+str(p))
    manifest = json.loads(report_path.read_text(encoding='utf-8'))
    need(manifest.get('result') == 'REAL JIELI LINK + FM812 FWSC REVIEW CANDIDATE' and
         manifest.get('flash_approved') is False and
         manifest.get('device_access') is False and
         manifest.get('baseline_fm811_app_sha256') == PIN_811_APP,
         'review report does not match expected lineage or safety gates')
    parent = parent_path.read_bytes()
    candidate = release.read_bytes()
    need(sha(parent) == PIN_808, 'FM808 parent changed')
    need(sha(candidate) == manifest.get('firmware_sha256'),
         'FM812 candidate SHA differs from build report')
    original_logical,original_parts = fw.parse(parent,'FM-1_808')
    candidate_logical,candidate_parts = fw.parse(candidate,'FM-1_812')
    old = fw.decrypt_flash(original_parts[0]['raw'])
    new = fw.decrypt_flash(candidate_parts[0]['raw'])
    need(len(candidate)==len(parent) and len(new)==len(old),
         'manufacturer package length changed')
    need([x['raw'] for x in candidate_parts[1:]] ==
         [x['raw'] for x in original_parts[1:]],
         'non-flash UFW member drift')
    need(new[:0x4000]==old[:0x4000] and new[be.CFG:]==old[be.CFG:],
         'bootloader, CFG, VM or flash tail changed')
    a=be.section_rows(old)
    b=be.section_rows(new)
    need(a.keys()==b.keys(), 'JLFS member list changed')
    for key in a:
        for field in ('name','offset','length','attr'):
            need(a[key][field]==b[key][field], 'JLFS geometry changed: '+key)
    need(b['vm']['offset']==0x93000 and b['vm']['length']==0x56000,
         'manufacturer NOR storage reservation moved')
    need(fw.crc(new[be.APP:be.APP+be.APP_LEN]) == b['app']['data_crc'],
         'app.bin JLFS CRC mismatch')
    need(fw.crc(new[0x4020:be.CFG+be.CFG_LEN]) == b['area']['data_crc'],
         'app-area JLFS CRC mismatch')
    count=manifest.get('lean_linked_app_bytes')
    need(type(count) is int and count>0 and count<346992 and
         manifest.get('app_bytes_recovered')==346992-count and
         manifest.get('ram_remaining_bytes',0)>=3072,
         'app savings/remaining RAM not measured by linker')
    linked = (out/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
    need(sha(linked)==manifest.get('lean_linked_app_sha256') and
         len(linked)==count, 'linked app hash or size does not match report')
    replaced=linked.replace(b'FM-1_994',b'FM-1_812')
    need(linked.count(b'FM-1_994')==2 and new[be.APP:be.APP+count]==replaced,
         'FM812 linked entry does not match packaged app')
    need(new[be.APP+count:be.APP+be.APP_LEN]==b'\xff'*(be.APP_LEN-count),
         'non-FF data after application')
    need(replaced.count(MARK)==1 and replaced.count(b'FM-1_812')==2,
         'NOR-only marker/identity absent or duplicated')
    for label in ('app','area'):
        need(a[label]['length']==b[label]['length'],
             'JLFS app sector length changed')
    print('PASS FM812 PREFLIGHT — READ ONLY')
    print('FM811 linked app:',346992,'bytes')
    print('FM812 linked app:',count,'bytes')
    print('App bytes reclaimed:',346992-count)
    print('RAM remaining:',manifest['ram_remaining_bytes'])
    print('Firmware SHA-256:',sha(candidate))
    print('Bootloader/CFG/VM and all nonflash members unchanged')
    print('NOT FLASH APPROVED — preserve full NOR backups before owner trial')
    return manifest


if __name__ == '__main__':
    try:
        check()
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print('STOP FM812 preflight:',exc,file=sys.stderr)
        raise SystemExit(1)
