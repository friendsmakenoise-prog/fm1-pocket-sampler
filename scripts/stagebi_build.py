#!/usr/bin/env python3
"""Temporary FM-1_805 factory-playback NOR provisioner, audit-before-flash.

Exact known-booting FM793 source + verified FM804 SAVE adapter + Stage AZ ABC.
Only additive Stage BI BBX2 service and USB dispatcher; no audio array moves.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
APP_OLD=581564
MARK=b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED'

def sha(b):return hashlib.sha256(b).hexdigest()
def check(cond,msg):
 if not cond:raise RuntimeError('STOP Stage BI: '+msg)
def source(root):
 sys.path.insert(0,str(root/'scripts'))
 import stagebe_build as be
 original=(root/'hardware/ac791n/reference/FM793_verified_source.c').read_text()
 src=be.transform(original)
 anchor='#include "stageaz_bbx_receipt_service.c"'
 check(src.count(anchor)==1,'Stage AZ USB service include changed')
 src=src.replace(anchor,anchor+'\n#include "stagebi_provisioner_service.c"',1)
 anchor='if (!bbx_receipt_service()) {'
 check(src.count(anchor)==1,'Stage AZ USB dispatch changed')
 src=src.replace(anchor,'if (!stagebi_usb_service() && !bbx_receipt_service()) {',1)
 for s in 'ABC':check(src.count(f'BB420_SOURCE_{s}[BB_CHOP_BREAK_FRAMES]')==1,
                       'factory sample deleted or duplicated: '+s)
 for needle in ('#include "stagebe_bbu_flash_adapter.c"',
                '#include "stagebe_project_journal.c"',
                'if (boot_recovery_requested())'):
  check(src.count(needle)==1, 'existing feature changed: '+needle)
 check('stagebf_onecopy_runtime.c' not in src and 'stagebh_onecopy_hal_service.c' not in src,
       'link-only playback substitution leaked into provisioner')
 return src

def build(root):
 sys.path.insert(0,str(root/'hardware/ac791n/tools'))
 import build_beta01 as base
 out=root/'hardware/ac791n/build/stagebi_provisioner';out.mkdir(parents=True,exist_ok=True)
 gen=root/'hardware/ac791n/build/beta43_src';prj=root/'hardware/ac791n/project'
 required=[gen/'bboy_msfa_core.c',root/'hardware/ac791n/beta3/app.ld',
  root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',
  *(prj/n for n in ['stagebi_provisioner_service.c','stagebf_onecopy.c','stagebf_onecopy.h',
    'stagebg_wire.c','stagebg_wire.h','stageaz_bbx_receipt_service.c',
    'stagebe_project_journal.c','stagebe_project_journal.h','stagebe_bbu_flash_adapter.c'])]
 for p in required:check(p.is_file(),'missing dependency '+str(p))
 src=source(root);(out/'bboy_beta43.c').write_text(src)
 hal=root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal';srcdir=root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
 '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
 '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),
 '-I'+str(out.relative_to(root))]
 base.tc('cc','-c',root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
 for p,n in ((gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43')):
  base.tc('cc',*flags,'-c',p,'-o',out/(n+'.o'))
 elf=out/'StageBI_FM805_PROVISION_REVIEW.elf'
 base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
         out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o','-o',elf)
 syms=base.tc('common/bin/objdump','-t',elf)
 for sec in ('text','ram_text','data'):
  base.tc('common/bin/objcopy','-O','binary','-j','.'+sec,elf,out/(sec+'.bin'))
 app=bytearray((out/'text.bin').read_bytes())
 for sec,sym in (('ram_text','_rt_load'),('data','_data_load')):
  chunk=(out/(sec+'.bin')).read_bytes()
  if chunk:
   gap=base.symval(syms,sym)-base.APP_XIP-len(app)
   check(gap>=0,'link section overlap '+sec)
   app+=b'\xff'*gap+chunk
 app+=b'\xff'*(-len(app)%4)
 ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
 fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
 check(app[:4]==bytes.fromhex('04818000'),'entry point changed')
 # Temporary provisioner requires +BBX2 code while still retaining original
 # 230,400 bytes of playable factory sounds. The exact app geometry is fixed.
 check(len(app)<=APP_OLD-8192,f'app exceeds non-negotiable 8 KiB reserve: {len(app)}')
 check(ram<=98304 and fast<=24576,f'RAM budget exceeded {ram}/{fast}')
 check(app.count(MARK)==1,'temporary physical provisioner absent')
 check(app.count(b'STAGEAZ803-ABC-REHEARSAL')==1,'BBX1 receiver lost')
 check(app.count(b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000')==1,'SAVE/LOAD lost')
 check(app.count(b'FM-1_994')==2,'identity anchors changed')
 check(b'STAGEBF805-LINK-ONLY-ABC-ONECOPY' not in app,'link-only playback code included')
 original=(root/'hardware/ac791n/reference/FM793_verified_source.c').read_text()
 from stageaz_verify_audio import audio_by_name
 arrays=audio_by_name(root/'hardware/ac791n/reference/FM793_verified_source.c')
 for k,v in arrays.items():check(app.count(v)==1,'playable sample missing/duplicated '+k)
 (out/'StageBI_FM805_APP.bin').write_bytes(app)
 result={'result':'JIELI LINK PASS — PENDING FWSC BINARY AUDIT','identity':'FM-1_805',
    'mode':'TEMPORARY provisioning; original A/B/C factory playback not replaced',
    'app_bytes':len(app),'unallocated_app_tail':APP_OLD-len(app),
    'ram_data_bss':ram,'fast_ram':fast,'app_sha256':sha(app),
    'elf_sha256':sha(elf.read_bytes()),'save_load_adapter':'EXACT Stage BE',
    'bbx1_receipt':'EXACT Stage AZ','bbx2':'device-confirmed initial NOR provision only',
    'flash_write_scope':'0xA0000..0xD8FFF only','candidate_flash_approved':False}
 (out/'StageBI_Link_Report.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result,indent=2))
 return result

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=ROOT)
 args=p.parse_args();build(args.repo.resolve())
if __name__=='__main__':main()
