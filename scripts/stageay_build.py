#!/usr/bin/env python3
"""Stage AY / FM-1_802: meaningful boot-fault isolation, firmware writes LOCKED.

Unlike AX, this diagnostic CANNOT read A/B/C sample partitions from boot,
background CRC, playback or BBX1 (all sample reads route to a read-denied stub).
The actual PIE/JieLi linker must run on the Mac; this script never flashes.
"""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PARENT_APP_SHA='5edfdeb5b4399e9fcf91fb2c3e4c9638bcdb952a0a047494f39048bfe7e87189'
PARENT_FIRMWARE_SHA='4ad8d1eec8fb8d2e7569efdf03bea5c6c5a06c107cc37279579b0e210e5a28dd'
ORIGINAL_APP_SIZE=333284
MARKER=b'STAGEAY802-NO-SAMPLE-XIP-READS'
RESERVE=16384

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError('STOP Stage AY: '+msg)
def exactly(src,needle,replace,label):
 need(src.count(needle)==1,label+' anchor count '+str(src.count(needle)))
 return src.replace(needle,replace,1)

def replace_c_function(src,signature,new_body):
 """Replace only the *definition* with verified nested-brace scanning."""
 need(src.count(signature)==1,'C function anchor not unique: '+signature)
 a=src.index(signature); start=src.index('{',a+len(signature))
 # Definitions under test have no pre-body macros or compound literals.
 depth=0;end=None
 for i in range(start,len(src)):
  c=src[i]
  if c=='{':depth+=1
  elif c=='}':
   depth-=1
   if depth==0:end=i+1;break
 need(end is not None,'unbalanced C function: '+signature)
 old=src[start:end]
 need('{' in old and '}' in old,'malformed source function')
 return src[:start]+new_body+src[end:]

def transform(src):
 need(src.count('static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)')==1,
      'single verified sample routing function missing')
 need(src.count('static int stageaw_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n)')==1,
      'single validation reader missing')
 need(src.count('#include "stageax_storage_bridge.c"')==1,'Stage AX bridge missing')
 need(src.count('stageax_boot_epoch_ms=bb_ms();')==1,'Stage AX quarantine hook missing')
 need(src.count('if(flash_ok)stageaw_validation_reset();')==1,'safe initial invalidation absent')
 need(src.count('BB420_SOURCE_A[')==0 and src.count('BB420_SOURCE_B[')==0 and
      src.count('BB420_SOURCE_C[')==0,'embedded phrase audio returned')
 # Never evaluate FM1_XIP sample pointers even when a flash controller is ready.
 src=replace_c_function(src,'static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)',
      '{ (void)track; (void)idx; return 0xFFu; /* Stage AY: all phrases silent */ }')
 src=replace_c_function(src,'static int stageaw_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n)',
      '{ (void)ctx; (void)off; (void)dst; (void)n; return -1; /* no sample read */ }')
 src=exactly(src,'#include "stageax_storage_bridge.c"',
      '#include "stageay_storage_bridge.c"\n'
      'static const char stageay_read_lock_marker[] __attribute__((used)) = "STAGEAY802-NO-SAMPLE-XIP-READS";',
      'read-lock bridge include')
 need(src.count('return 0xFFu; /* Stage AY: all phrases silent */')==1,'route lock lost')
 need(src.count('return -1; /* no sample read */')==1,'XIP read lock lost')
 return src

def compile_on_mac(root:Path):
 hw=root/'hardware/ac791n'; out=hw/'build/stageay_link';out.mkdir(parents=True,exist_ok=True)
 parent=hw/'build/stageax_link';prj=hw/'project'
 try:
  a=json.loads((parent/'StageAX_Link_Report.json').read_text())
  need(a.get('result')=='LINK SUCCESS — REVIEW ONLY' and a.get('app_sha256')==PARENT_APP_SHA,
       'exact FM-1_801 JieLi parent link missing')
  parent_app=(parent/'StageAX_FM801_APP_REVIEW_ONLY.bin').read_bytes()
  need(sha(parent_app)==PARENT_APP_SHA and len(parent_app)==ORIGINAL_APP_SIZE,'parent app bytes changed')
  src=transform((parent/'bboy_beta43.c').read_text())
  bridge=(prj/'stageay_storage_bridge.c').read_text()
  need('#define STAGEAY_WRITE_GATE 0u' in bridge and
       'stageaw_storage.write_authorised=0u' in bridge and
       'STAGEAY802-NO-PHYSICAL-WRITES' in bridge and
       'stageaw_validation_tick();' not in bridge,
       'strict bridge isolation missing')
  (out/'bboy_beta43.c').write_text(src)
  (out/'stageay_storage_bridge.c').write_text(bridge)
  shutil.copyfile(parent/'stagean_bbu_disabled.c',out/'stagean_bbu_disabled.c')
  gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
  for path in (gen/'bboy_msfa_core.c',hw/'beta3/app.ld',prj/'bbau_onecopy_tx.c',prj/'bbav_bbx1_abc.c',prj/'stageaw_crc_job.c'):
   need(path.is_file(),'missing historical JieLi dependency '+str(path))
  sys.path.insert(0,str(hw/'tools'));import build_beta01 as base
  flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
    '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
    '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
  files=[(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
   (prj/'bbau_onecopy_tx.c','bbau_onecopy_tx'),(prj/'bbav_bbx1_abc.c','bbav_bbx1_abc'),
   (prj/'stageaw_crc_job.c','stageaw_crc_job')]
  for path,name in files:base.tc('cc',*flags,'-c',path,'-o',out/(name+'.o'))
  elf=out/'StageAY_FM802_BOOT_ISOLATION_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',out/'crt0.o',
       out/'bboy_beta43.o',out/'bboy_msfa_core.o',out/'bbau_onecopy_tx.o',
       out/'bbav_bbx1_abc.o',out/'stageaw_crc_job.o','-o',elf)
  sym=base.tc('common/bin/objdump','-t',elf)
  for name in ('text','ram_text','data'):
   base.tc('common/bin/objcopy','-O','binary','-j','.'+name,elf,out/(name+'.bin'))
  app=bytearray((out/'text.bin').read_bytes())
  for section,symbol in (('ram_text','_rt_load'),('data','_data_load')):
   chunk=(out/(section+'.bin')).read_bytes()
   if chunk:
    gap=base.symval(sym,symbol)-base.APP_XIP-len(app)
    need(gap>=0,'overlapping linker section '+section)
    app+=b'\xff'*gap+chunk
  app+=b'\xff'*(-len(app)%4)
  ram=base.symval(sym,'_bss_end')-base.RAM_ORIGIN
  fast=base.symval(sym,'_rt_end')-base.symval(sym,'_rt_start')
  need(app[:4]==bytes.fromhex('04818000'),'app entry code changed')
  need(len(app)<=ORIGINAL_APP_SIZE,'isolated app does not fit EXACT parent JLFS app.bin length')
  need(len(app)<=0x5a000-0x4120-383-RESERVE,'application reserve exceeded')
  need(ram<=98304 and fast<=24576,'RAM budget exceeded')
  need(bytes(app).count(b'FM-1_994')==2,'JieLi compiled identity count')
  need(bytes(app).count(MARKER)==1,'read-lock marker missing in linked image')
  need(b'STAGEAY802-NO-PHYSICAL-WRITES' in app,'write gate marker missing in linked image')
  (out/'StageAY_FM802_APP_REVIEW_ONLY.bin').write_bytes(app)
  report={'result':'LINK SUCCESS — BOOT ISOLATION REVIEW ONLY','identity':'FM-1_802',
   'source_firmware':'FM-1_801','parent_app_bytes':ORIGINAL_APP_SIZE,'linked_app_bytes':len(app),
   'padding_to_same_parent_app_file_bytes':ORIGINAL_APP_SIZE-len(app),
   'ram_data_bss':ram,'fast_ram':fast,'reserve_above_16KiB':0x5a000-0x4120-383-RESERVE-len(app),
   'app_sha256':sha(app),'elf_sha256':sha(elf.read_bytes()),
   'phrase_playback':'FORCED SILENT; no A/B/C sample reads',
   'sample_xip_reader':'COMPILED READ-DENIED STUB',
   'background_sample_crc':'DISABLED',
   'writes':'COMPILED OUT / NO HARDWARE FLASH WRITES',
   'device_installation_approved':False}
  (out/'StageAY_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps(report,indent=2))
 except BaseException as e:
  (out/'StageAY_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),
      'device_installation_approved':False},indent=2)+'\n')
  raise

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 compile_on_mac(a.repo.resolve())
if __name__=='__main__':main()
