#!/usr/bin/env python3
"""BK11L: package real BK11K NOR bank firmware as FM-1_810 REVIEW ONLY.

No firmware upload, MIDI, NOR erase, device access, or installation. The candidate
is not approved for flashing: A/B/C NOR preservation and Companion FM810
backup/recovery still need physical verification. SLOOP USR3 overlaps the
B-Boy-only trial allocation at D9000..DAFFF; this is a deliberate compatibility
limitation, NOT verified manufacturer ownership.
"""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN_FM808='6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e'
PIN_BASE_SOURCE='b4cb5c6ece21d9c06d72445de231588f75f0faa411b108f60da95f6ba9a9f607'
PIN_BASE_FRAGMENT='e4bddeec9421ce2313cffefc696247a97cd2aa00ae744938b1a5b9ddb92c3247'
OLD='FM-1_808';NEW='FM-1_810'
BASE=Path('hardware/ac791n/build/stagebk9_factory_free')
LINK=Path('hardware/ac791n/build/stagebk11k_physical_link')
DEST=Path('hardware/ac791n/build/stagebk11l_fm810_nor_candidate')
SOURCE='BK11K_FM808_PHYSICAL_DX7_SOURCE_ONLY.c'
APP='StageBK9_FM808_APP_LINK_ONLY.bin'
PARENT='FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
NAME='FM1_BBoy_BK11L_FM-1_810_NOR_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
MARKERS=(
 b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR',
 b'STAGEAZ803-ABC-REHEARSAL',
 b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000',
 b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED',
 b'BK11K-DX7-D9000-DB000-PHYSICAL-BBOY-ONLY-REVIEW',
)

class Stop(RuntimeError):pass
def need(cond,reason):
 if not cond:raise Stop(reason)
def sha(x):return hashlib.sha256(x).hexdigest()
def read(root,rel):
 p=root/rel
 need(p.is_file() and not p.is_symlink(),'missing or symlinked input '+str(p))
 return p.read_bytes()

def source_gate(root):
 src=read(root,LINK/SOURCE)
 need(b'#include "bk11k_firmware_service.c"' in src and
      src.count(b'#include "bk11k_firmware_service.c"')==1,
      'not BK11K physical firmware source')
 need(src.count(b'bk11k_boot_mount();')==1 and
      src.count(b'bk11j_usb_service()')==1 and
      b'!stagebi_usb_service() && !bbx_receipt_service()' in src,
      'DX7 NOR mount, USB dispatch, or legacy sample service changed')
 need(b'#include "bk11j_firmware_service.c"' not in src,
      'obsolete write-locked USB service still included')
 need(sha(read(root,BASE/'StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c'))==PIN_BASE_SOURCE,
      'original FM808 generated source not pinned')
 need(sha(read(root,Path('hardware/ac791n/project/stagebk9_nor_abc_playback.c')))==PIN_BASE_FRAGMENT,
      'original FM808 sample playback fragment not pinned')
 hal=read(root,Path('hardware/ac791n/project/bk11k_nor_hal.c'))
 service=read(root,Path('hardware/ac791n/project/bk11k_firmware_service.c'))
 writer=read(root,Path('hardware/ac791n/project/bk11k_bank_write.c'))
 need(b'#define BK11K_BASE 0x000D9000u' in hal and
      b'#define BK11K_END  0x000DB000u' in hal,
      'DX7 two-sector physical bounds changed')
 need(b'FL_IN(addr,4096u,BK11K_BASE,BK11K_END)' in hal and
      b'FL_IN(addr,n,BK11K_BASE,BK11K_END)' in hal,
      'RAM-function storage boundary checks changed')
 need(b'state=bk11k_region_state();' in service and
      b'state>=0' in service and
      b'bk11j_runtime.backup_proven' in service and
      b'BB430_BTN_HOME' in service and b'BB430_BTN_SEL' in service,
      'foreign occupancy, backup or physical button gate missing')
 need(b'#define BK11K_PHYSICAL_BACKEND 1' in service and
      b'if(f->erase4k(f->context,f->base)!=0 ||' in writer,
      'expected write-capable physical firmware not in tree')
 return src

def link_gate(root):
 source_gate(root)
 # Rebuild every time: don't consume a stale application from another stage.
 sys.path.insert(0,str(root/'scripts'))
 import stagebk11k_physical_link as k
 k.build(root,True)
 linked=read(root,LINK/APP)
 elf=read(root,LINK/'StageBK9_FM808_REVIEW_ONLY.elf')
 src=read(root,LINK/SOURCE)
 need(len(linked)%4==0 and linked[:4]==bytes.fromhex('04818000'),
      'JieLi linked app entry or alignment not authenticated')
 need(len(linked)<=581564-8192,'insufficient 8KiB existing application reserve')
 need(linked.count(b'FM-1_994')==2,'compiler version identity not unique')
 for mark in MARKERS:need(linked.count(mark)==1,'lost or duplicated required firmware marker '+repr(mark))
 need(b'BK11F-CUSTOM-DX7-ROM-REVIEW-ONLY' not in linked,
      'ROM-only custom bank survived link')
 need(b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in linked,
      'obsolete sample router survived link')
 # All final output SHA values are taken from current real linker results.
 return linked,{'linked_app_sha256':sha(linked),'linked_elf_sha256':sha(elf),
                'linked_source_sha256':sha(src),'linked_app_bytes':len(linked)}

def make(root,parent,linked,*,fixture=False):
 """Pure packaging function. fixture=True is IN-MEMORY unit testing only."""
 sys.path.insert(0,str(root/'scripts'))
 import stageaz_fwsc as fw
 import stagebe_package as be
 need(sha(parent)==PIN_FM808,'FM808 firmware parent bytes do not match known-good hash')
 logical,parts=fw.parse(parent,OLD)
 plain=fw.decrypt_flash(parts[0]['raw'])
 rows=be.section_rows(plain)
 for label,value in [('area',be.AREA_LEN),('app',be.APP_LEN)]:
  need(rows[label]['length']==value,'JLFS file length changed '+label)
 need(rows['app']['offset']==be.APP-0x4000 and
      rows['cfg']['offset']==be.CFG-0x4000 and
      rows['cfg']['length']==be.CFG_LEN,'app or CFG geometry moved')
 need(rows['vm']['offset']==0x93000 and rows['vm']['length']==0x56000,
      'manufacturer VM reservation changed')
 need(len(linked)%4==0 and linked[:4]==bytes.fromhex('04818000'),
      'application entry or alignment changed')
 need(len(linked)<=be.APP_LEN-8192,'insufficient 8KiB tail margin')
 need(linked.count(b'FM-1_994')==2,'linked app must have exactly two original identity placeholders')
 if not fixture:
  for mark in MARKERS:need(linked.count(mark)==1,'linked firmware missing marker '+repr(mark))
  need(b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in linked,'legacy sample router linked')
 replaced=linked.replace(b'FM-1_994',NEW.encode())
 need(replaced.count(NEW.encode())==2 and b'FM-1_994' not in replaced,
      'identity replacement failed')
 app=replaced+b'\xff'*(be.APP_LEN-len(replaced))
 changed=bytearray(plain)
 changed[be.APP:be.APP+be.APP_LEN]=app
 fw.set_jlfs_crc(changed,0x4020,app)
 fw.set_jlfs_crc(changed,0x4000,changed[0x4020:be.CFG+be.CFG_LEN])
 newrows=be.section_rows(changed)
 for label in rows:
  for field in ('name','offset','length','attr'):
   need(rows[label][field]==newrows[label][field],
        f'JLFS metadata changed {label}.{field}')
 need(changed[:0x4000]==plain[:0x4000],'manufacturer bootloader changed')
 need(changed[be.CFG:]==plain[be.CFG:],'CFG, VM or tail image changed')
 allow={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
 need(all(i in allow or be.APP<=i<be.CFG
          for i,(old,new) in enumerate(zip(plain,changed)) if old!=new),
      'plaintext firmware changed outside app and JLFS CRCs')
 need(fw.crc(app)==newrows['app']['data_crc'],'JLFS app CRC mismatch')
 need(fw.crc(changed[0x4020:be.CFG+be.CFG_LEN])==newrows['area']['data_crc'],
      'JLFS app area CRC mismatch')
 result=fw.rewrap(parent,logical,fw.encrypt_flash(bytes(changed)),NEW)
 _,after=fw.parse(result,NEW)
 need(fw.decrypt_flash(after[0]['raw'])==bytes(changed),'encryption roundtrip mismatch')
 need([p['raw'] for p in after[1:]]==[p['raw'] for p in parts[1:]],
      'firmware non-flash UFW member changed')
 return result

def build(root):
 linked,link_data=link_gate(root)
 parent=read(root,BASE/PARENT)
 result=make(root,parent,linked)
 out=root/DEST
 need(not out.is_symlink(),'candidate output directory symlinked')
 out.mkdir(parents=True,exist_ok=True)
 fp=out/NAME
 rp=out/'BK11L_FM810_Review_Report.json'
 need(not fp.is_symlink() and not rp.is_symlink(),'output path is symlinked')
 fp.write_bytes(result)
 need(sha(fp.read_bytes())==sha(result),'output FWSC integrity mismatch')
 report={'stage':'BK11L','result':'REAL JIELI LINK + FM810 NOR DX7 FWSC REVIEW CANDIDATE',
         'parent_fm808_sha256':PIN_FM808,'identity':NEW,
         'fwsc_sha256':sha(result),**link_data,
         'source_parent_sha256':PIN_BASE_SOURCE,
         'nor_candidate':'0xD9000..0xDAFFF inside SLOOP USR3 / manufacturer VM',
         'bank_format_bytes':8192,'physical_write_path_linked':True,
         'firmware_installed':False,'device_access':False,'flash_permission':False,
         'existing_A_B_C_samples_must_be_backed_up_and_restorable_before_flash':True,
         'updater_retention_unproven':True,
         'companion_FM810_identity_and_0x04_live_transfer_not_ready':True,
         'code_rollback_does_not_restore_erased_NOR_data':True,
         'geometry_unchanged':True,'bootloader_unchanged':True,
         'other_UFW_members_unchanged':True,
         'next':'Prove A/B/C recovery, verify empty or owned D9000 region, then controlled FM810 install; Companion explicit live upload after ACK/readback testing'}
 rp.write_text(json.dumps(report,indent=2)+'\n')
 print('PASS BK11L: Real FM810 NOR-backed DX7 firmware CANDIDATE packaged')
 print('APP: ',link_data['linked_app_bytes'],'bytes')
 print('SHA256:',sha(result))
 print('CANDIDATE:',fp)
 print('REVIEW ONLY — DO NOT FLASH. Existing FM808 remains installed.')
 print('STOP before installation: external updater may erase A/B/C samples; confirmed backups + restoration are required.')
 return report

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--package-review-only',action='store_true')
 p.add_argument('--repo',type=Path,default=ROOT)
 a=p.parse_args()
 try:
  need(a.package_review_only,'explicit --package-review-only required; no flashing is performed')
  build(a.repo.resolve())
  return 0
 except Exception as e:
  print('STOP BK11L:',e,file=sys.stderr)
  return 1
if __name__=='__main__':raise SystemExit(main())
