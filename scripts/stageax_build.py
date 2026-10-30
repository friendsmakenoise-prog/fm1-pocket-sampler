#!/usr/bin/env python3
"""Stage AX: consolidate A-only and ABC firmware engines (READ-ONLY candidate).

Derives from the authenticated FM-1_800 Stage AW generated source; preserves all
samples, sequencer, FM, UI and boot logic. Link artifacts are diagnostic; no
on-device actions. Historical build scripts remain untouched.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path

MARKER='BBX1-ABC-STAGED-AX-801-WRITE-LOCKED'
PARENT_APP_SHA='91f9eeec274377bbead3fcd57462df06c029b6b52a6328c1bd68110a73ef9844'
POOL_START=0x5a000
RESERVE=16384

def sha(v):return hashlib.sha256(v).hexdigest()
def need(c,m):
 if not c:raise ValueError('STOP Stage AX: '+m)
def once(src,old,new,label):
 need(src.count(old)==1,label+' anchor count '+str(src.count(old)))
 return src.replace(old,new,1)

# Stage AX source transform: preserve proven startup/recovery ordering, and
# refuse ALL candidate sample-slot XIP reads until 5 seconds after the boot
# splash. This isolates one source of early startup faults, but DOES NOT
# certify the changed JLFS layout or authorize a device installation.
def transform(src):
    need(src.count('static stageaw_crc_job stageaw_boot;')==1,'AW boot-state anchor count')
    need(src.count('bb40_boot_splash();')==1,'known-good splash anchor count')
    need(src.count('#include "stageaw_storage_bridge.c"')==1,'AW receiver anchor count')
    need(src.count('if(flash_ok)stageaw_validation_reset();')==1,'AW CRC reset anchor count')
    need('stageax_boot_epoch_ms' not in src,'source appears previously modified')
    need('BB420_SOURCE_A[' not in src and 'BB420_SOURCE_B[' not in src and
         'BB420_SOURCE_C[' not in src,'embedded samples unexpectedly returned')
    src=once(src,'static stageaw_crc_job stageaw_boot;',
             'static stageaw_crc_job stageaw_boot;\nstatic uint32_t stageax_boot_epoch_ms;',
             'boot grace timestamp declaration')
    src=once(src,'    bb40_boot_splash();',
             '    bb40_boot_splash();\n    stageax_boot_epoch_ms=bb_ms();',
             'boot grace timestamp after normal splash')
    src=once(src,'#include "stageaw_storage_bridge.c"',
             '#include "stageax_storage_bridge.c"','new locked receiver')
    need(src.index('if (boot_recovery_requested())')<src.index('bb40_boot_splash();'),
         'normal hardware recovery order changed')
    need(src.index('bb40_boot_splash();')<src.index('stageax_boot_epoch_ms=bb_ms();'),
         'boot grace epoch not after splash')
    return src

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=Path('.'));args=ap.parse_args()
 root=args.repo.resolve();hw=root/'hardware/ac791n';out=hw/'build/stageax_link';out.mkdir(parents=True,exist_ok=True)
 parent=hw/'build/stageaw_link';prj=hw/'project'
 try:
  report=json.loads((parent/'StageAW_Link_Report.json').read_text())
  need(report.get('result')=='LINK SUCCESS — REVIEW ONLY','Stage AW JieLi link not successful')
  need(report.get('app_sha256')==PARENT_APP_SHA,'Stage AW parent compiled app SHA mismatch')
  source=(parent/'bboy_beta43.c').read_text()
  new=transform(source)
  bridge=(prj/'stageax_storage_bridge.c').read_text()
  need('#define STAGEAX_WRITE_GATE 0u' in bridge and
       'stageaw_storage.write_authorised=0u' in bridge and MARKER in bridge,
       'physical write lock absent')
  need('stageaw_locked_erase' in bridge and 'stageaw_locked_program' in bridge,
       'write stubs absent')
  (out/'bboy_beta43.c').write_text(new)
  (out/'stageax_storage_bridge.c').write_text(bridge)
  import shutil
  shutil.copyfile(parent/'stagean_bbu_disabled.c',out/'stagean_bbu_disabled.c')
  gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
  sys.path.insert(0,str(hw/'tools'));import build_beta01 as base
  flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
    '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
    '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
  files=[(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
     (prj/'bbau_onecopy_tx.c','bbau_onecopy_tx'),(prj/'bbav_bbx1_abc.c','bbav_bbx1_abc'),
     (prj/'stageaw_crc_job.c','stageaw_crc_job')]
  for path,stem in files:base.tc('cc',*flags,'-c',path,'-o',out/(stem+'.o'))
  elf=out/'StageAX_FM801_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',out/'crt0.o',
     out/'bboy_beta43.o',out/'bboy_msfa_core.o',out/'bbau_onecopy_tx.o',
     out/'bbav_bbx1_abc.o',out/'stageaw_crc_job.o','-o',elf)
  syms=base.tc('common/bin/objdump','-t',elf)
  for part in ('text','ram_text','data'):
   base.tc('common/bin/objcopy','-O','binary','-j','.'+part,elf,out/(part+'.bin'))
  app=bytearray((out/'text.bin').read_bytes())
  for part,sym in (('ram_text','_rt_load'),('data','_data_load')):
   data=(out/(part+'.bin')).read_bytes()
   if data:
    gap=base.symval(syms,sym)-base.APP_XIP-len(app)
    need(gap>=0,'overlapping '+part+' section')
    app+=b'\xff'*gap+data
  app+=b'\xff'*(-len(app)%4)
  ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
  fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
  # Explicitly measure if consolidation fits, do not silently sacrifice reserve.
  budget=POOL_START-0x4120-383-RESERVE
  need(app[:4]==bytes.fromhex('04818000'),'boot entry changed')
  need(len(app)<=budget,'16KiB guard exceeded by '+str(len(app)-budget)+' bytes')
  need(ram<=98304 and fast<=24576,'RAM headroom exceeded')
  need(bytes(app).count(b'FM-1_994')==2,'linked original identity count')
  need(bytes(app).count(MARKER.encode())==1,'compiled bridge marker missing')
  need(b'BBX1-ABC-STAGED-AW-800-WRITE-LOCKED' not in app,'old AV bridge linked')
  (out/'StageAX_FM801_APP_REVIEW_ONLY.bin').write_bytes(app)
  result={'result':'LINK SUCCESS — REVIEW ONLY','identity':'FM-1_801',
    'app_bytes':len(app),'parent_app_bytes':int(report['app_bytes']),
    'change_from_stageaw_bytes':len(app)-int(report['app_bytes']),
    'app_budget_with_16KiB_reserve':budget,'margin_above_16KiB_reserve':budget-len(app),
    'ram_data_bss':ram,'fast_ram':fast,'app_sha256':sha(app),'elf_sha256':sha(elf.read_bytes()),
    'compiled_objects':[x[1]+'.o' for x in files],
    'removed_from_link':['none; previous A-only NOR routines remain absent'],
    'runtime_boot_validation':'5s post-splash quarantine, then bounded 256B-per-idle-tick CRC',
    'protocol':'BBX1 ABC; 0x16/0x17/0x18 read-only; destructive write locked',
    'write_authorised':False,'device_flash_approved':False}
  (out/'StageAX_Link_Report.json').write_text(json.dumps(result,indent=2)+'\n')
  print(json.dumps(result,indent=2))
 except BaseException as e:
  (out/'StageAX_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),'device_flash_approved':False},indent=2)+'\n')
  raise
if __name__=='__main__':main()
