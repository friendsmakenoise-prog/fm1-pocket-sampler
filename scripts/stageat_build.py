#!/usr/bin/env python3
"""Stage AT: real JieLi source integration/link, no device operations.
Uses the existing Stage AO compiled source and frozen VM-disabled bridge.
Wires BBX1 to the Stage AM transaction adapter but write-authorisation stays 0.
"""
from __future__ import annotations
import hashlib, argparse,sys,shutil,json
from pathlib import Path

def need(q,msg):
 if not q:raise SystemExit('STOP Stage AT: '+msg)
def sha(x):return hashlib.sha256(x).hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 root=a.repo.resolve();hw=root/'hardware/ac791n';prj=hw/'project';out=hw/'build/stageat_link';parent=hw/'build/stagear_link';out.mkdir(parents=True,exist_ok=True)
 original=parent/'bboy_beta43.c';need(original.is_file() and (parent/'StageAR_Link_Report.json').is_file(),'successful Stage AR source/link missing')
 need(json.loads((parent/'StageAR_Link_Report.json').read_text()).get('result')=='LINK SUCCESS — REVIEW ONLY','Stage AR link not successful')
 s=original.read_text();anchor='#include "stagear_storage_bridge.c"'
 need(s.count(anchor)==1,'Stage AR integrated USB bridge anchor changed')
 need(s.count('stageao_validate_boot();')==1 and s.count('#include "stagean_bbu_disabled.c"')==1,'boot/sample or manufacturer VM lock missing')
 need(s.count('FM-1_994')>=2 and 'FM-1_793' not in s,'source lineage/compiled identity changed')
 new=s.replace(anchor,'#include "stageat_storage_bridge.c"',1)
 need(new.count('stageat_storage_bridge.c')==1 and 'stagear_storage_bridge.c' not in new,'source replacement failed')
 # Pin host-tested source components before the target compiler is invoked.
 expected={
  'stageat_storage_bridge.c':'88a36b197ca9479c1eb38edfaed5af84703402f5f79d2287257681af408d2ba8',
  'bba_slot.c':'54d15eca926127a1606621a56fc3c6bc4b0d1e17b4a49adcebe70a8a066cef93',
  'bba_bbx1.c':'971f0f73a95a467089d80bd8d7c692b94961b83548c142701b9d6ac2b72a13ed',
 }
 for name,digest in expected.items():
  f=prj/name
  need(f.is_file() and sha(f.read_bytes())==digest,'unexpected source digest: '+name)
 candidate=(prj/'stageat_storage_bridge.c').read_text()
 need('#define STAGEAT_WRITE_GATE 0u' in candidate and 'write_authorised=0u' in candidate,'Stage AT fixed write-lock missing')
 need('bbu_device_write(void *ctx,const uint8_t *bytes,size_t n)' in (parent/'stagean_bbu_disabled.c').read_text() and 'io.write_approved=0' in (parent/'stagean_bbu_disabled.c').read_text(),'VM journal locking source absent')
 (out/'bboy_beta43.c').write_text(new)
 shutil.copyfile(prj/'stageat_storage_bridge.c',out/'stageat_storage_bridge.c')
 shutil.copyfile(parent/'stagean_bbu_disabled.c',out/'stagean_bbu_disabled.c')
 gen=hw/'build/beta43_src';hal=hw/'.deps/sloop-fm1/firmware/hal';srcdir=hw/'.deps/sloop-fm1/firmware/src'
 need((gen/'bboy_msfa_core.c').is_file() and (hw/'beta3/app.ld').is_file(),'historical JieLi linker inputs absent')
 sys.path.insert(0,str(hw/'tools'));import build_beta01 as base
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
 '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),'-I'+str(gen.relative_to(root)),
 '-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
 try:
  base.tc('cc','-c',hw/'.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
  for p,name in [(gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'bboy_beta43.c','bboy_beta43'),
        (prj/'bba_slot.c','bba_slot'),(prj/'bba_bbx1.c','bba_bbx1')]:
   base.tc('cc',*flags,'-c',p,'-o',out/(name+'.o'))
  elf=out/'StageAT_FM797_REVIEW_ONLY.elf'
  base.tc('pi32v2/bin/ld','--gc-sections','-T',hw/'beta3/app.ld',
    out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o',out/'bba_slot.o',out/'bba_bbx1.o','-o',elf)
  sym=base.tc('common/bin/objdump','-t',elf)
  for section in ('text','ram_text','data'):
   base.tc('common/bin/objcopy','-O','binary','-j','.'+section,elf,out/(section+'.bin'))
  image=bytearray((out/'text.bin').read_bytes())
  for section,name in [('ram_text','_rt_load'),('data','_data_load')]:
   part=(out/(section+'.bin')).read_bytes()
   if part:
    gap=base.symval(sym,name)-base.APP_XIP-len(image)
    need(gap>=0,'section overlap: '+section)
    image+=b'\xff'*gap+part
  image+=b'\xff'*(-len(image)%4)
  ram=base.symval(sym,'_bss_end')-base.RAM_ORIGIN
  fast=base.symval(sym,'_rt_end')-base.symval(sym,'_rt_start')
  need(image[:4]==bytes.fromhex('04818000'),'unexpected CPU boot stub')
  need(len(image)<=0x80000-0x4120-16384,'application/cfg+reserve overlaps Sample A slot')
  need(ram<=98304 and fast<=24576,'RAM/fast RAM overrun')
  need(bytes(image).count(b'FM-1_994')==2 and b'FM-1_793' not in image,'linked compiler 994 identity not exactly twice')
  # This specific string proves the new service was retained after dead-code elimination.
  need(bytes(image).count(b'BBX1-ABC-CAP-AT-797-WRITE-LOCKED')==1,'Stage AT bridge marker absent')
  result=out/'StageAT_FM797_APP_REVIEW_ONLY.bin';result.write_bytes(image)
  report={'result':'LINK SUCCESS — REVIEW ONLY','product':'FM-1_797','app_bytes':len(image),
   'application_budget_with_16KiB_reserve':0x80000-0x4120-16384,
   'ram_data_bss':ram,'ram_data_bss_limit':98304,'fast_ram':fast,'fast_ram_limit':24576,
   'app_sha256':sha(image),'elf_sha256':sha(elf.read_bytes()),
   'usb_bbx1_handler':'Existing BBX1 A receiver plus read-only A status 0x16 and ABC capability 0x17','sample_a_boot_crc':'existing Stage AO CRC retained; post-ACTIVATE revalidation wired',
   'flash_driver':'SFC address-aware writer included; execution permanently locked',
   'project_vm_writer':'disabled (Stage AN)','write_authorised':False,
   'hardware_installation_approved':False, 'status_query_opcode':'0x16 A CRC; 0x17 ABC capability read-only, WRITE LOCKED', 'project_and_backup_authority':'UNGRANTED'}
  (out/'StageAT_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps(report,indent=2))
 except BaseException as e:
  (out/'StageAT_Link_Report.json').write_text(json.dumps({'result':'STOP','reason':str(e),'hardware_installation_approved':False, 'status_query_opcode':'0x16 A CRC; 0x17 ABC capability read-only, WRITE LOCKED', 'project_and_backup_authority':'UNGRANTED'},indent=2)+'\n')
  raise
if __name__=='__main__':main()
