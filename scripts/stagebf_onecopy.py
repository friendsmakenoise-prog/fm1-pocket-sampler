#!/usr/bin/env python3
"""FM805 LINK-ONLY one-copy study, original FM793 + proven FM804 SAVE lineage.

This tool NEVER packages a .fwsc and NEVER writes to an FM-1. It constructs
read-only source routed to the three user-sample slots. A later build must
finish provisioning, flash write/USB activation, ownership and XIP proofs.
"""
from __future__ import annotations
import argparse,hashlib,json,re,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REF_SHA='e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
SAMPLES={'A':0xA0400,'B':0xB3400,'C':0xC6400}
SIZE=76800

def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,msg):
 if not ok:raise ValueError('STOP Stage BF: '+msg)

def source_arrays(src:str)->dict[str,bytes]:
 found={}
 pat=r'static const uint8_t BB420_SOURCE_([ABC])\[BB_CHOP_BREAK_FRAMES\]\s*=\s*\{([^}]*)\};'
 for match in re.finditer(pat,src,re.S):
  slot=match.group(1);nums=re.findall(r'\d+',match.group(2));value=bytes(int(x) for x in nums)
  check(len(value)==SIZE,'unexpected '+slot+' size '+str(len(value)))
  check(slot not in found,'duplicate original sample '+slot)
  found[slot]=value
 check(set(found)==set('ABC'),'source audio missing')
 return found

def transform(original:str,base_transform=None):
 check(sha(original.encode())==REF_SHA,'original FM793 reference checksum mismatch')
 if base_transform is None:
  sys.path.insert(0,str(ROOT/'scripts'))
  import stagebe_build
  base_transform=stagebe_build.transform
 result=base_transform(original)
 recordings=source_arrays(result)
 for slot,pos in SAMPLES.items():
  pattern=r'static const uint8_t BB420_SOURCE_'+slot+r'\[BB_CHOP_BREAK_FRAMES\]\s*=\s*\{[^}]*\};'
  definition=f'#define BB420_SOURCE_{slot} ((const uint8_t *)(uintptr_t)FM1_XIP(0x{pos:X}u))'
  result,n=re.subn(pattern,lambda _:definition,result,count=1,flags=re.S)
  check(n==1,'could not remove factory '+slot+' audio array')
 pat=r'_Static_assert\(sizeof\(BB420_SOURCE_[ABC]\) / sizeof\(BB420_SOURCE_[ABC]\[0\]\) == BB_CHOP_BREAK_FRAMES,\s*"[^"]+"\);'
 result,n=re.subn(pat,'',result,flags=re.S)
 check(n==3,'original sample length guards changed')
 needle='static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {'
 check(result.count(needle)==1,'playback pointer anchor changed')
 result=result.replace(needle,'#include "stagebf_onecopy_runtime.c"\n_Static_assert(BB_CHOP_BREAK_FRAMES == 76800u, "A/B/C payload size");\n'+needle,1)
 line='return idx < ref->frames ? ref->bytes[idx] : 0xFFu;'
 new='return idx < ref->frames && stagebf_slot_ready[track < 2u ? track : 2u] ? ref->bytes[idx] : 0xFFu;'
 check(result.count(line)==1,'sample decoder route changed')
 result=result.replace(line,new,1)
 boot='flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;'
 check(result.count(boot)==1,'proven boot marker changed')
 result=result.replace(boot,boot+'\n    if (flash_ok) { fl_plain_window_init(); stagebf_scan_boot_slots(); }',1)
 check(result.count('stagebe_bbu_flash_adapter.c')==1 and
       result.count('stagebe_project_journal.c')==1 and
       result.count('stageaz_bbx_receipt_service.c')==1,'existing SAVE or BBX1 services missing')
 check(all(bytes_data[:256].hex() not in result for bytes_data in recordings.values()),
       'original A/B/C audio appears as hex in transformed source')
 check('BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]' not in result,'factory A array survived')
 return result,recordings

def prepare(root:Path,run_link=False):
 original=(root/'hardware/ac791n/reference/FM793_verified_source.c').read_text()
 src,arrays=transform(original)
 dest=root/'hardware/ac791n/build/stagebf_onecopy';dest.mkdir(parents=True,exist_ok=True)
 name='FM1_805_ONECOPY_LINK_ONLY.c';(dest/name).write_text(src)
 report={'state':'SOURCE VERIFIED — LINK-ONLY — DO NOT FLASH',
 'no_factory_audio_embedded_in_source':all('static const uint8_t BB420_SOURCE_'+s not in src for s in 'ABC'),
 'firmware_identity_proposed':'FM-1_805 (not produced)',
 'project_save_load':'FM-1_804 adapter retained, not modified',
 'usb_abc_receipt':'Stage AZ service retained, no sample writes',
 'sample_mapping':{k:hex(v) for k,v in SAMPLES.items()},
 'source_bytes':len(src.encode()),'source_sha256':sha(src.encode()),
 'reclaimed_uncompiled_source_data_bytes':SIZE*3,
 'flash_file_generated':False,'physical_boot_approved':False,
 'major_blockers':['plain XIP boot/read proof','actual NOR HAL adapter + USB protocol',
                   'sound pre-provisioning before replacing embedded sounds','JieLi link/geometry/ram audit',
                   'M-UPGRADE preservation of user NOR sample sectors'],
 'factory_library_original_sha256':{k:sha(v) for k,v in arrays.items()}}
 (dest/'StageBF_Source_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print('PASS source one-copy transform; source:',dest/name)
 if run_link:
  link(root,src,dest,report)
 return report

def link(root:Path,src:str,out:Path,report:dict):
 sys.path.insert(0,str(root/'hardware/ac791n/tools'))
 import build_beta01 as base
 gen=root/'hardware/ac791n/build/beta43_src';prj=root/'hardware/ac791n/project'
 needed=[gen/'bboy_msfa_core.c',root/'hardware/ac791n/beta3/app.ld',
         root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',prj/'stagebf_onecopy_runtime.c']
 for p in needed:check(p.is_file(),'Mac linker dependency missing '+str(p))
 hal=root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
 srcdir=root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
 flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
        '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
        '-I'+str(gen.relative_to(root)),'-I'+str(prj.relative_to(root)),'-I'+str(out.relative_to(root))]
 base.tc('cc','-c',root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
 for path,name in ((gen/'bboy_msfa_core.c','bboy_msfa_core'),(out/'FM1_805_ONECOPY_LINK_ONLY.c','bboy_onecopy')):
  base.tc('cc',*flags,'-c',path,'-o',out/(name+'.o'))
 elf=out/'FM1_805_LINK_ONLY_DO_NOT_FLASH.elf'
 base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
         out/'crt0.o',out/'bboy_onecopy.o',out/'bboy_msfa_core.o','-o',elf)
 syms=base.tc('common/bin/objdump','-t',elf)
 for sec in ('text','ram_text','data'):
  base.tc('common/bin/objcopy','-O','binary','-j','.'+sec,elf,out/(sec+'.bin'))
 app=bytearray((out/'text.bin').read_bytes())
 for sect,sym in (('ram_text','_rt_load'),('data','_data_load')):
  chunk=(out/(sect+'.bin')).read_bytes()
  if chunk:
   gap=base.symval(syms,sym)-base.APP_XIP-len(app)
   check(gap>=0,'link sections overlap at '+sect)
   app+=b'\xff'*gap+chunk
 app+=b'\xff'*(-len(app)%4)
 ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
 fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
 check(app[:4]==bytes.fromhex('04818000'),'entry stub changed')
 check(len(app)<=581564-16384,'APP does not fit preserved layout with 16KB reserve')
 check(ram<=98304 and fast<=24576,'RAM budget exceeded')
 check(app.count(b'STAGEBF805-LINK-ONLY-ABC-ONECOPY')==1,'runtime marker absent')
 check(app.count(b'STAGEAZ803-ABC-REHEARSAL')==1,'ABC receipt lost')
 check(app.count(b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000')==1,'working SAVE lost')
 # Prevent accidental factory fallback: no original *raw* 76,800 byte sound in app.
 _,originals=transform((root/'hardware/ac791n/reference/FM793_verified_source.c').read_text())
 for slot,data in originals.items():check(data not in app,'embedded factory '+slot+' remains')
 # Only .bin for independent appraisal, NOT a JLFS-wrapped FLASHABLE image.
 candidate=out/'FM1_805_LINK_ONLY_DO_NOT_FLASH_APP.bin';candidate.write_bytes(app)
 report.update(link_state='LINK ONLY (not device-tested)',linked_app_bytes=len(app),
               link_tail_bytes=581564-len(app),ram_data_bss=ram,fast_ram=fast,
               linked_app_sha256=sha(app),linked_elf_sha256=sha(elf.read_bytes()),
               flash_file_generated=False)
 (out/'StageBF_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print('PASS link-only app, app length:',len(app),'unallocated tail:',581564-len(app))

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'))
 p.add_argument('--link',action='store_true',help='link with installed JieLi Mac compiler; NO FWSC')
 a=p.parse_args();prepare(a.repo.resolve(),a.link)
if __name__=='__main__':main()
