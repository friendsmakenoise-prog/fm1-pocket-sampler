#!/usr/bin/env python3
"""Stage AW: consolidate A-only and ABC firmware engines (READ-ONLY candidate).

Derives from the successful linked Stage AV generated source; preserves all
samples, sequencer, FM, UI and boot logic. Link artifacts are diagnostic; no
on-device actions. Historical build scripts remain untouched.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path

MARKER='BBX1-ABC-STAGED-AW-800-WRITE-LOCKED'
PARENT_APP_SHA='165250403470ecae59b39fe5ec1cb41c77eb26e51f41fce163c7ef64ef77a2d3'
POOL_START=0x5a000
RESERVE=16384

def sha(v):return hashlib.sha256(v).hexdigest()
def need(c,m):
 if not c:raise ValueError('STOP Stage AW: '+m)
def once(src,old,new,label):
 need(src.count(old)==1,label+' anchor count '+str(src.count(old)))
 return src.replace(old,new,1)

# Stage AW source transform: audited AV boot CRC is moved from boot to
# bounded, foreground increments. Exact source is required; fail closed.
import stageav_build as prior
BOOT='''static uint8_t bba_a_valid;
static uint8_t bbau_bc_valid[2];
#include "stageaw_crc_job.h"
static stageaw_crc_job stageaw_boot;
static int stageaw_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t i;const volatile uint8_t *p;(void)ctx;
 if(!dst||!n||off<0x5a000u||off>=0x93000u||n>0x93000u-off)return -1;
 p=(const volatile uint8_t*)FL_XIP(off);
 for(i=0;i<n;i++)dst[i]=p[i];
 return 0;
}
static void stageaw_validation_reset(void){
 bba_a_valid=0u;bbau_bc_valid[0]=bbau_bc_valid[1]=0u;
 stageaw_crc_reset(&stageaw_boot);
}
static void stageaw_validation_tick(void){
 (void)stageaw_crc_tick(&stageaw_boot,stageaw_xip_read,0);
 bba_a_valid=(stageaw_boot.valid_mask&1u)?1u:0u;
 bbau_bc_valid[0]=(stageaw_boot.valid_mask&2u)?1u:0u;
 bbau_bc_valid[1]=(stageaw_boot.valid_mask&4u)?1u:0u;
}
'''

def transform(src):
 need(src.count(prior.BOOT)==1,'authenticated AV startup CRC source not found')
 need(src.count('if(flash_ok)stageav_validate_boot();')==1,'AV boot trigger count')
 need(src.count('#include "stageav_storage_bridge.c"')==1,'AV bridge count')
 need('BB420_SOURCE_A[' not in src and 'BB420_SOURCE_B[' not in src and
      'BB420_SOURCE_C[' not in src,'ROM phrases reappeared')
 new=src.replace(prior.BOOT,BOOT,1)
 new=once(new,'if(flash_ok)stageav_validate_boot();',
          'if(flash_ok)stageaw_validation_reset();','boot-time CRC removal')
 new=once(new,'#include "stageav_storage_bridge.c"',
          '#include "stageaw_storage_bridge.c"','foreground staged bridge')
 need(new.count('stageaw_validation_tick();')==0,
      'staged CRC service must live only in bridge')
 need('stageav_validate_boot' not in new,'old monolithic boot CRC survived')
 return new

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=Path('.'));args=ap.parse_args()
 root=args.repo.resolve();hw=root/'hardware/ac791n';out=hw/'build/stageaw_link';out.mkdir(parents=True,exist_ok=True)
 parent=hw/'build/stageav_link';prj=hw/'project'
 try:
  report=json.loads((parent/'StageAV_Link_Report.json').read_text())
  need(report.get('result')=='LINK SUCCESS — REVIEW ONLY','Stage AV JieLi link not successful')
  need(report.get('app_sha256')==PARENT_APP_SHA,'Stage AV parent image not pinned')
  source=(parent/'bboy_beta43.c').read_text()
  new=transform(source)
  bridge=(prj/'stageaw_storage_bridge.c').read_text()
  need('#define STAGEAW_WRITE_GATE 0u' in bridge and
       'stageaw_storage.write_authorised=0u' in bridge and MARKER in bridge,
       'physical write lock absent')
  need('stageaw_locked_erase' in bridge and 'stageaw_locked_program' in bridge,
       'write stubs absent')
  (out/'bboy_beta43.c').write_text(new)
  (out/'stageaw_storage_bridge.c').write_text(bridge)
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
  elf=out/'StageAW_FM800_REVIEW_ONLY.elf'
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
  need(b'BBX1-ABC-UNIFIED-AV-799-WRITE-LOCKED' not in app,'old AV bridge linked')
  (out/'StageAW_FM800_APP_REVIEW_ONLY.bin').write_bytes(app)
  result={'result':'LINK SUCCESS — REVIEW ONLY','identity':'FM-1_800',
    'app_bytes':len(app),'parent_app_bytes':int(report['app_bytes']),
    'change_from_stageav_bytes':len(app)-int(report['app_bytes']),
    'app_budget_with_16KiB_reserve':budget,'margin_above_16KiB_reserve':budget-len(app),
    'ram_data_bss':ram,'fast_ram':fast,'app_sha256':sha(app),'elf_sha256':sha(elf.read_bytes()),
    'compiled_objects':[x[1]+'.o' for x in files],
    'removed_from_link':['none additionally; AV already removed A-only NOR routines'],
    'runtime_boot_validation':'bounded 256B-per-foreground-tick CRC after SFC ready',
    'protocol':'BBX1 ABC; 0x16/0x17/0x18 read-only validation status',
    'write_authorised':False,'device_flash_approved':False}
  (out/'StageAW_Link_Report.json').write_text(json.dumps(result,indent=2)+'\n')
  print(json.dumps(result,indent=2))
 except BaseException as e:
  (out/'StageAW_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),'device_flash_approved':False},indent=2)+'\n')
  raise
if __name__=='__main__':main()
