#!/usr/bin/env python3
"""Stage AV: consolidate A-only and ABC firmware engines (READ-ONLY candidate).

Derives from the successful linked Stage AU generated source; preserves all
samples, sequencer, FM, UI and boot logic. Link artifacts are diagnostic; no
on-device actions. Historical build scripts remain untouched.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path

MARKER='BBX1-ABC-UNIFIED-AV-799-WRITE-LOCKED'
PARENT_APP_SHA='214cb4100bd4ce534409bf26565af16a07c6e5f50654030b6d8548cd7a9bf83d'
POOL_START=0x5a000
RESERVE=16384

def sha(v):return hashlib.sha256(v).hexdigest()
def need(c,m):
 if not c:raise ValueError('STOP Stage AV: '+m)
def once(src,old,new,label):
 need(src.count(old)==1,label+' anchor count '+str(src.count(old)))
 return src.replace(old,new,1)

# Common boot CRC for all 3 active slots, never an additional ROM copy.
BOOT='''static uint8_t bba_a_valid;
static uint8_t bbau_bc_valid[2];
#include "bbau_onecopy_tx.h"
static int stageav_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t i;const volatile uint8_t *p;(void)ctx;
 if(!dst||!n||off<0x5a000u||off>=0x93000u||n>0x93000u-off)return -1;
 p=(const volatile uint8_t*)FL_XIP(off);
 for(i=0;i<n;i++)dst[i]=p[i];
 return 0;
}
static void stageav_validate_boot(void){
 bbau_io io={0};
 io.read=stageav_xip_read;io.owned_by_bboy=1u;
 bba_a_valid=bbau_validate(&io,0u)==BBAU_OK?1u:0u;
 bbau_bc_valid[0]=bbau_validate(&io,1u)==BBAU_OK?1u:0u;
 bbau_bc_valid[1]=bbau_validate(&io,2u)==BBAU_OK?1u:0u;
}
'''

def transform(src):
 need(src.count('#include "stageau_storage_bridge.c"')==1,'Stage AU bridge missing')
 need(src.count('static uint8_t bba_a_valid;')==1,'A validity flag missing')
 need(src.count('static uint8_t bbau_bc_valid[2];')==1,'B/C validity flag missing')
 need(src.count('stageao_validate_boot();')==1 and src.count('bbau_validate_bc_boot();')==1,
      'Stage AU startup validators must both be present')
 need(src.count('BB420_SOURCE_A[')==0 and src.count('BB420_SOURCE_B[')==0 and
      src.count('BB420_SOURCE_C[')==0,'ROM audio arrays must remain eliminated')
 left=src.index('static uint8_t bba_a_valid;')
 right=src.index('static const bbah_phrase_ref bbah_rom_phrases[3]',left)
 original=src[left:right]
 need(original.count('stageao_xip_read')>=1 and original.count('bbau_validate_bc_boot')>=1,
      'original A/B/C boot validation block unexpected')
 need(original.count('stageao_validate_boot')==1,'original A validator unexpected')
 src=src[:left]+BOOT+src[right:]
 src=once(src,'if(flash_ok){stageao_validate_boot(); bbau_validate_bc_boot();}',
          'if(flash_ok)stageav_validate_boot();','late SFC-ready validation')
 src=once(src,'#include "stageau_storage_bridge.c"',
          '#include "stageav_storage_bridge.c"','single ABC BBX1 firmware bridge')
 need('stageao_xip_read' not in src and 'bbau_validate_bc_boot' not in src and
      'stageao_validate_boot' not in src,'legacy validation survived')
 need(src.count('stageav_validate_boot();')==1,'new boot validation hooked once')
 return src

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=Path('.'));args=ap.parse_args()
 root=args.repo.resolve();hw=root/'hardware/ac791n';out=hw/'build/stageav_link';out.mkdir(parents=True,exist_ok=True)
 parent=hw/'build/stageau_link';prj=hw/'project'
 try:
  report=json.loads((parent/'StageAU_Link_Report.json').read_text())
  need(report.get('result')=='LINK SUCCESS — REVIEW ONLY','Stage AU JieLi link not successful')
  need(report.get('app_sha256')==PARENT_APP_SHA,'Stage AU parent image not pinned')
  source=(parent/'bboy_beta43.c').read_text()
  new=transform(source)
  bridge=(prj/'stageav_storage_bridge.c').read_text()
  need('#define STAGEAV_WRITE_GATE 0u' in bridge and
       'stageav_storage.write_authorised=0u' in bridge and MARKER in bridge,
       'physical write lock absent')
  need('stageav_locked_erase' in bridge and 'stageav_locked_program' in bridge,
       'write stubs absent')
  (out/'bboy_beta43.c').write_text(new)
  (out/'stageav_storage_bridge.c').write_text(bridge)
  import shutil
  shutil.copyfile(parent/'stagean_bbu_disabled.c',out/'stagean_bbu_disabled.c')
  gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
  sys.path.insert(0,str(hw/'tools'));import build_beta01 as base
  flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
    '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
    '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
  files=[(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
     (prj/'bbau_onecopy_tx.c','bbau_onecopy_tx'),(prj/'bbav_bbx1_abc.c','bbav_bbx1_abc')]
  for path,stem in files:base.tc('cc',*flags,'-c',path,'-o',out/(stem+'.o'))
  elf=out/'StageAV_FM799_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',out/'crt0.o',
     out/'bboy_beta43.o',out/'bboy_msfa_core.o',out/'bbau_onecopy_tx.o',
     out/'bbav_bbx1_abc.o','-o',elf)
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
  need(b'BBX1-ABC-ONECOPY-AU-798-WRITE-LOCKED' not in app,'old bridge linked')
  (out/'StageAV_FM799_APP_REVIEW_ONLY.bin').write_bytes(app)
  result={'result':'LINK SUCCESS — REVIEW ONLY','identity':'FM-1_799',
    'app_bytes':len(app),'parent_app_bytes':int(report['app_bytes']),
    'change_from_stageau_bytes':len(app)-int(report['app_bytes']),
    'app_budget_with_16KiB_reserve':budget,'margin_above_16KiB_reserve':budget-len(app),
    'ram_data_bss':ram,'fast_ram':fast,'app_sha256':sha(app),'elf_sha256':sha(elf.read_bytes()),
    'compiled_objects':[x[1]+'.o' for x in files],
    'removed_from_link':['bba_slot.o','bba_bbx1.o','legacy A-only NOR routines'],
    'runtime_boot_validation':'one ABC CRC validator after SFC ready',
    'protocol':'BBX1 slots A=0 B=1 C=2; 0x16/0x17 read-only',
    'write_authorised':False,'device_flash_approved':False}
  (out/'StageAV_Link_Report.json').write_text(json.dumps(result,indent=2)+'\n')
  print(json.dumps(result,indent=2))
 except BaseException as e:
  (out/'StageAV_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),'device_flash_approved':False},indent=2)+'\n')
  raise
if __name__=='__main__':main()
