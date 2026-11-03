#!/usr/bin/env python3
"""Beta 1.0.1 source/link: MARKED recovery + A/B/C swap + DX7 NOR.

Parent is the exact Beta 1.0.0 transform of canonical BK11K/known FM808.
NO FWSC, no firmware updater, no MIDI or physical device access.
"""
from __future__ import annotations
import argparse,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN_SERVICE='70d20bb59b4258143352c3393f2f40cf952ff2ff73e42838ecba9331438549a6'
PIN_POLICY='070843de5c44f947e702aaf9013bc094f766adaae32e0675b4d123d803d39b34'
PIN_BETA100_BUILDER='16592927cd661c98c5d38e896300dfc29f38420af9bc4598f14cbf4b121751e3'
PIN_RECOVERY='7de700cc86776e6fab928329e70f893b7acceaf949aeefd6f63e5ec52c5cc192'
PIN_NEW_SERVICE='1dc976ab4b1d41ef88c1acd1d0a2f1c654dda8773b6007ecd8eeac5d010ed5eb'


def need(ok,why):
    if not ok:raise RuntimeError('STOP Beta 1.0.1: '+why)

def sha(x):return hashlib.sha256(x).hexdigest()

def build(root:Path,link:bool):
    sys.path.insert(0,str(root/'scripts'))
    p=root/'hardware/ac791n/project'
    for path,expected in (
      (p/'beta100_abc_swap_service.c',PIN_SERVICE),
      (p/'beta100_abc_policy.c',PIN_POLICY),
      (root/'scripts/beta100_firmware_link.py',PIN_BETA100_BUILDER),
    ):
        need(path.is_file() and not path.is_symlink() and sha(path.read_bytes())==expected,
             'Beta 1.0.0 pinned parent changed: '+str(path))
    for filename,pin in (('beta101_abc_recovery.c',PIN_RECOVERY),
                         ('beta101_abc_swap_service.c',PIN_NEW_SERVICE)):
        path=p/filename
        need(path.is_file() and not path.is_symlink() and sha(path.read_bytes())==pin,
             'Beta 1.0.1 source missing or altered: '+filename)
    import beta100_firmware_link as parent
    parent.build(root,False) # This itself pins the exact canonical BK11K parent.
    old=(root/'hardware/ac791n/build/beta100_sample_swap/BBOY_Beta_1_0_0_FM811_SOURCE_ONLY.c').read_text()
    anchor='#include "beta100_abc_swap_service.c"'
    need(old.count(anchor)==1,'Beta100 swap-service include not unique')
    new=old.replace(anchor,'#include "beta101_abc_swap_service.c"',1)
    need(new.count('bk11j_usb_service()')==1,'DX7 0x04 dispatch lost')
    need(new.count('bk11k_boot_mount();')==1,'DX7 boot bank mount lost')
    need(new.count('stagebi_usb_service() && !bbx_receipt_service()')==1,
         'sample/BBX1/OTA dispatch changed')
    need('BB420_SOURCE_' not in new,'factory sample audio reintroduced')
    service=(p/'beta101_abc_swap_service.c').read_text()
    recovery=(p/'beta101_abc_recovery.c').read_text()
    for x in ('B101_BEGIN_RECOVER','B101_INTERRUPTED','beta101_erase_and_mark',
              'state==B101_INTERRUPTED','stagebi_hal_erase','stagebi_hal_prog',
              'beta100_backed_up_on_wire'):
        need(x in (service+recovery),'recovery gate missing: '+x)
    need('B101_MARK_OFFSET 32u' in recovery and 'B101_MARK_BYTES 16u' in recovery,
         'one-copy header marker geometry changed')
    out=root/'hardware/ac791n/build/beta101_recovery'
    need(not out.is_symlink(),'source output directory symlinked')
    out.mkdir(parents=True,exist_ok=True)
    target=out/'BBOY_Beta_1_0_1_FM811_SOURCE_ONLY.c'
    need(not target.is_symlink(),'output file symlinked')
    target.write_text(new)
    print('PASS BETA 1.0.1: exact FM808/BK11K/Beta100 parent plus marked A/B/C recovery assembled')
    if link:
        import stagebk9_factory_free as bk9
        report={}
        bk9.actual_link(root,out,target,report)
        need(report.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'real JieLi link failed')
        need(report.get('factory_audio_absent_in_linked_app') is True,
             'embedded factory audio unexpectedly survived')
        need(report.get('ram_remaining',0)>=3072,'less than 3 KiB RAM headroom')
        print('PASS BETA 1.0.1: real JieLi link; app bytes',report['linked_app_bytes'],
              '| RAM remaining',report['ram_remaining'])
    print('SOURCE/LINK ONLY — FM808 remains installed. NO FWSC. DO NOT FLASH.')
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--link',action='store_true')
    p.add_argument('--repo',type=Path,default=ROOT)
    args=p.parse_args()
    try:build(args.repo.resolve(),args.link);return 0
    except Exception as exc:print('STOP BETA 1.0.1:',exc,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
