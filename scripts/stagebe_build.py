#!/usr/bin/env python3
"""FM-1_804: restore onboard SAVE with pinned FM803-compatible ABC rehearsal.

This is a real hardware firmware candidate, NOT a partition migration. The Mac
must cross-compile and link. This code never opens hardware or runs an updater.
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

REF_SRC_SHA='e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
REF_FW_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
APP_START=0x4120
OLD_APP_LENGTH=581564
TAIL_MIN=16384
PROTOCOL_MARK=b'STAGEAZ803-ABC-REHEARSAL'
PERSIST_MARK=b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000'

def sha(v):return hashlib.sha256(v).hexdigest()
def need(cond,msg):
 if not cond:raise RuntimeError('STOP Stage BE: '+msg)
def once(t,a,b,desc):
 need(t.count(a)==1,desc+' anchor count '+str(t.count(a)))
 return t.replace(a,b,1)

def transform(s):
 need(sha(s.encode('utf-8'))==REF_SRC_SHA,'source is not exact known-booting FM-1_793 lineage')
 need(s.count('BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]')==1 and
      s.count('BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES]')==1 and
      s.count('BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]')==1,
      'original embedded A/B/C source arrays not uniquely preserved')
 # Preserve everything musical, the recovery key/OTA functions and boot order.
 s=once(s,'#include "bbx_receipt_service.c"',
      '#include "stageaz_bbx_receipt_service.c"','ABC USB receiver')
 s=once(s,'#include "bbu_flash_adapter.c"',
      '#include "stagebe_bbu_flash_adapter.c"','relocate bounded project SAVE adapter')
 s=once(s,'#include "bbu_sector_journal.c"',
      '#include "stagebe_project_journal.c"','Stage BD corrected project A/B journal')
 need(s.count('#include "stagebe_bbu_flash_adapter.c"')==1 and
      s.count('#include "stagebe_project_journal.c"')==1 and
      s.count('#include "stageaz_bbx_receipt_service.c"')==1,'new adapters not routed')
 need(s.count('flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;')==1 and
      s.count('if (boot_recovery_requested())')==1,'critical original boot/recovery anchors missing')
 return s

def build(root:Path):
 out=root/'hardware/ac791n/build/stagebe_link';out.mkdir(parents=True,exist_ok=True)
 ref=root/'hardware/ac791n/reference';prj=root/'hardware/ac791n/project'
 need(sha((ref/'FM793_verified_image.fwsc').read_bytes())==REF_FW_SHA,'parent firmware changed')
 src=transform((ref/'FM793_verified_source.c').read_text())
 (out/'bboy_beta43.c').write_text(src)
 need(sha((out/'bboy_beta43.c').read_bytes())!=REF_SRC_SHA,'no source changes')
 gen=root/'hardware/ac791n/build/beta43_src'
 hal=root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
 srcdir=root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
 needed=[gen/'bboy_msfa_core.c',root/'hardware/ac791n/beta3/app.ld',
         root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',prj/'stageaz_bbx_receipt_core.c',
         prj/'stageaz_bbx_receipt_core.h',prj/'stageaz_bbx_receipt_service.c',prj/'stagebe_bbu_flash_adapter.c',
         prj/'stagebe_project_journal.c',prj/'stagebe_project_journal.h']
 for path in needed:need(path.is_file(),'missing build dependency '+str(path))
 sys.path.insert(0,str(root/'hardware/ac791n/tools'))
 import build_beta01 as base
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
        '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
        '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),
        '-I'+str(out.relative_to(root))]
 base.tc('cc','-c',root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
 for path,name in ((gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43')):
  base.tc('cc',*flags,'-c',path,'-o',out/(name+'.o'))
 elf=out/'StageBE_FM804_AUDIT_FIRST.elf'
 base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
         out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o','-o',elf)
 syms=base.tc('common/bin/objdump','-t',elf)
 for k in ('text','ram_text','data'):
  base.tc('common/bin/objcopy','-O','binary','-j','.'+k,elf,out/(k+'.bin'))
 app=bytearray((out/'text.bin').read_bytes())
 for sect,symbol in (('ram_text','_rt_load'),('data','_data_load')):
  v=(out/(sect+'.bin')).read_bytes()
  if v:
   gap=base.symval(syms,symbol)-base.APP_XIP-len(app)
   need(gap>=0,'overlapping link sections '+sect)
   app+=b'\xff'*gap+v
 app+=b'\xff'*(-len(app)%4)
 ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
 fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
 need(app[:4]==bytes.fromhex('04818000'),'JieLi entry stub changed')
 need(len(app)<=OLD_APP_LENGTH-TAIL_MIN,
      f'linked app {len(app)} cannot preserve {TAIL_MIN}B flash reserve in EXACT original geometry')
 need(ram<=98304 and fast<=24576,'RAM resource limit')
 need(app.count(b'FM-1_994')==2,'generated original identity anchors changed')
 need(app.count(PROTOCOL_MARK)==1 and app.count(PERSIST_MARK)==1,
      'ABC receipt or bounded project SAVE not linked')
 need(b'BB789 EXPERIMENTAL VM PROJECT WRITE WINDOW' not in app and
      b'STAGEAZ803-NO-OEM-VM-WRITES' not in app,
      'legacy manufacturer-VM experimental flash writer survived link')
 need(b'BBX1RX791' not in app,'older A-only USB receiver remained linked')
 result_path=out/'StageBE_FM804_APP.bin';result_path.write_bytes(app)
 report={'result':'LINK SUCCESS — HARDWARE CANDIDATE FOR REVIEW','identity':'FM-1_804',
         'source_parent':'FM-1_793, known to boot on device',
         'app_bytes':len(app),'original_app_file_length':OLD_APP_LENGTH,
         'pad_to_original_app_length':OLD_APP_LENGTH-len(app),
         'required_unchanged_geometry':True,'minimum_code_reserve':TAIL_MIN,
         'remaining_unchanged_app_tail':OLD_APP_LENGTH-len(app),
         'ram_data_bss':ram,'fast_ram':fast,
         'app_sha256':sha(app),'elf_sha256':sha(elf.read_bytes()),
         'musical_audio':'ORIGINAL A/B/C EMBEDDED AND PLAYABLE',
         'new_software_feature':'persistent dual-slot BBP1/BBP2 project SAVE + original BBX1 A/B/C receipt',
         'manufacturer_vm_writes':'STILL LOCKED OUTSIDE EXPLICIT 0x97000..0x9AFFF PROJECT WINDOW',
         'flash_installation_approved':False,'project_nor_writes_enabled':True,'project_nor_window':'0x97000..0x9AFFF'}
 (out/'StageBE_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 root=a.repo.resolve();out=root/'hardware/ac791n/build/stagebe_link';out.mkdir(parents=True,exist_ok=True)
 try:build(root)
 except BaseException as e:
  (out/'StageBE_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e)},indent=2)+'\n')
  raise
if __name__=='__main__':main()
