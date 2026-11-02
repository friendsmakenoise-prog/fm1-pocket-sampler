#!/usr/bin/env python3
"""BK11K: physical B-Boy-only 0xD9000 DX7 bank integration, LINK-ONLY.
No .fwsc, no device connection, no flashing, no sample NOR operations.
"""
from __future__ import annotations
import argparse,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def require(cond,msg):
 if not cond:raise RuntimeError('STOP BK11K: '+msg)
def build(root,link):
 sys.path.insert(0,str(root/'scripts'))
 import stagebk11j_firmware_link as j
 src=j.source(root)
 include='#include "bk11j_firmware_service.c"'
 require(src.count(include)==1,'old 0x04 module injection drift')
 src=src.replace(include,'#include "bk11k_firmware_service.c"',1)
 anchor='    bk11h_prepare_before_audio(); /* fail-closed until NOR ownership certified */'
 require(src.count(anchor)==1,'boot mounting hook drift')
 src=src.replace(anchor,anchor+'\n    bk11k_boot_mount(); /* D9000: read only, verify entire image before use */',1)
 require(src.count('bk11j_usb_service()')==1,'0x04 USB dispatch drift')
 require(src.count('bk11k_boot_mount();')==1,'DX7 physical boot hook drift')
 require(src.count('bk11k_firmware_service.c')==1,'physical service include drift')
 p=root/'hardware/ac791n/project'
 for x in ('bk11k_firmware_service.c','bk11k_nor_hal.c','bk11k_bank_write.c','bk11k_wire.c','bk11k_wire.h'):
  require((p/x).is_file() and not (p/x).is_symlink(),'missing physical source '+x)
 t=(p/'bk11k_nor_hal.c').read_text();service=(p/'bk11k_firmware_service.c').read_text()
 require('#define BK11K_BASE 0x000D9000u' in t and '#define BK11K_END  0x000DB000u' in t,'physical NOR range drift')
 require('state>=0' in service and 'bk11j_runtime.backup_proven' in service,'owner and backup gate drift')
 require('stagebi_usb_service() && !bbx_receipt_service()' in src,'sample transport must remain')
 out=root/'hardware/ac791n/build/stagebk11k_physical_link'
 require(not out.is_symlink(),'output directory symlinked');out.mkdir(parents=True,exist_ok=True)
 dest=out/'BK11K_FM808_PHYSICAL_DX7_SOURCE_ONLY.c'
 require(not dest.is_symlink(),'output source symlinked')
 dest.write_text(src)
 print('PASS BK11K: B-Boy DX7 physical NOR interface and USB 0x04 integrated')
 print('SOURCE:',dest)
 if link:
  import stagebk9_factory_free as bk9
  data={};bk9.actual_link(root,out,dest,data)
  require(data.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH','JieLi link gate failed')
  app=(out/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
  require(app.count(b'BK11K-DX7-D9000-DB000-PHYSICAL-BBOY-ONLY-REVIEW')==1,'BK11K linked marker absent')
  require(data.get('factory_audio_absent_in_linked_app') is True,'factory sample audio reintroduced')
  require(data['ram_remaining']>=3072,'RAM remaining below conservative 3KiB gate')
  print('PASS BK11K: JieLi link; app bytes=',data['linked_app_bytes'],'RAM left=',data['ram_remaining'])
 print('SOURCE/LINK ONLY. NO FWSC. DO NOT FLASH. FM808 INSTALLED UNCHANGED.')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--link',action='store_true');ap.add_argument('--repo',type=Path,default=ROOT)
 a=ap.parse_args()
 try:build(a.repo.resolve(),a.link);return 0
 except Exception as e:print('STOP BK11K:',e);return 1
if __name__=='__main__':raise SystemExit(main())
