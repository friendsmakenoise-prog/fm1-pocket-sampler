#!/usr/bin/env python3
"""Create boot-geometry-preserving FM-1_804 candidate from FM-1_793 pinned assets.

Do not repoint cfg_tool, move partitions, shorten JLFS, or modify audio/data
outside app.bin. Does NOT run the Mac updater or approve a flash operation.
"""
from __future__ import annotations
import argparse,hashlib,json,struct,sys
from pathlib import Path
import stageaz_fwsc as f
import stagebe_build as b

OLD='FM-1_793';NEW='FM-1_804'
APP=0x4120;APP_LEN=581564;CFG=0x920dc;CFG_LEN=383
CARRIED={
 "A":(0x17176,"621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205"),
 "B":(0x29d76,"c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86"),
 "C":(0x3c976,"6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0")
}
AREA_LEN=582235

def need(ok,msg):f.require(ok,'Stage AZ: '+msg)
def section_rows(plain):return {k:f.jlfs(plain,pos) for k,pos in (
 ('area',0x4000),('app',0x4020),('cfg',0x4040),('vm',0x4060))}

def carry_original_audio(working_plain:bytes,linked:bytes):
 """Restore actual *played* FM793 audio after link; fail if bytes drift."""
 from stageaz_verify_audio import audio_by_name
 audio=audio_by_name(Path(__file__).resolve().parents[1]/'hardware/ac791n/reference/FM793_verified_source.c')
 app=bytearray(linked)
 for k,(pos,expected) in CARRIED.items():
  carrying=working_plain[APP+pos:APP+pos+76800]
  need(len(carrying)==76800 and f.sha(carrying)==expected,
       'original physical FM793 sample changed '+k)
  old_source=audio[k]
  need(bytes(app).count(old_source)==1,'linked original source audio not unique: '+k)
  off=app.find(old_source)
  app[off:off+76800]=carrying
  need(bytes(app).count(carrying)==1,'carried original audio duplicated: '+k)
 return bytes(app)

def make(parent,linked,fixture=False):
 need(f.sha(parent)==b.REF_FW_SHA,'not the EXACT working FM-1_793 reference')
 logical,orig_items=f.parse(parent,OLD)
 old=f.decrypt_flash(orig_items[0]['raw']);rows=section_rows(old)
 need(rows['area']['length']==AREA_LEN,'legacy app_area_head length changed')
 need(rows['app']['offset']==APP-0x4000 and rows['app']['length']==APP_LEN,
      'original app file length/offset changed')
 need(rows['cfg']['offset']==CFG-0x4000 and rows['cfg']['length']==CFG_LEN,
      'old cfg_tool location changed')
 need(rows['vm']['offset']==0x93000 and rows['vm']['length']==0x56000,
      'OEM VM descriptor changed')
 need(len(linked)%4==0 and linked[:4]==bytes.fromhex('04818000'),
      'JieLi application entry/word alignment')
 need(len(linked)<=APP_LEN-b.TAIL_MIN,'insufficient original tail reserve')
 if not fixture:
  need(linked.count(b'FM-1_994')==2,'two compiler identity references required')
  need(linked.count(b.PROTOCOL_MARK)==1,'ABC marker not linked')
  need(linked.count(b.PERSIST_MARK)==1,'bounded persistent project adapter not linked')
  need(b'BBX1RX791' not in linked,'old A-only receiver remains')
  need(b'BB789 EXPERIMENTAL VM PROJECT WRITE WINDOW' not in linked,'old VM writer remains')
  app=carry_original_audio(old,linked)
  app=bytes(app).replace(b'FM-1_994',NEW.encode())
 else:
  # Test packaging logic with existing firmware application, changing no code;
  # synthetic padding mutation tests ONLY. Never written as a firmware image.
  app=linked.replace(OLD.encode(),NEW.encode())
 app+=b'\xff'*(APP_LEN-len(app))
 new=bytearray(old)
 new[APP:APP+APP_LEN]=app
 f.set_jlfs_crc(new,0x4020,app)
 f.set_jlfs_crc(new,0x4000,new[0x4020:CFG+CFG_LEN])
 final_rows=section_rows(new)
 for key in rows:
  need(final_rows[key]['offset']==rows[key]['offset'] and
       final_rows[key]['length']==rows[key]['length'] and
       final_rows[key]['name']==rows[key]['name'],
       'JLFS descriptor changed: '+key)
 need(bytes(new[:0x4000])==old[:0x4000],'bootloader changed')
 need(bytes(new[CFG:])==old[CFG:],'OEM VM / cfg / flash reserve changed')
 need(bytes(new[0x4004:0x4020])==old[0x4004:0x4020] and
      bytes(new[0x4024:APP])==old[0x4024:APP],
      'JLFS fields other than checksums changed')
 need(f.crc(new[APP:APP+APP_LEN])==final_rows['app']['data_crc'],
      'new app CRC failed')
 need(f.crc(new[0x4020:CFG+CFG_LEN])==final_rows['area']['data_crc'],
      'new area CRC failed')
 out=f.rewrap(parent,logical,f.encrypt_flash(bytes(new)),NEW)
 _,res=f.parse(out,NEW)
 plain=f.decrypt_flash(res[0]['raw'])
 need(plain==bytes(new),'encrypted flash roundtrip')
 need([item['raw'] for item in res[1:]]==[item['raw'] for item in orig_items[1:]],
      'protected UFW members changed')
 changes=[i for i,(x,y) in enumerate(zip(old,plain)) if x!=y]
 need(all(i in (0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023)
              or APP<=i<CFG for i in changes),
      'plaintext modification outside app and header CRCs')
 # Verify all three exact, ACTUALLY FLASHED FM793 phrase streams survived.
 for key,(off,digest) in CARRIED.items():
  blob=old[APP+off:APP+off+76800]
  need(f.sha(blob)==digest and app.count(blob)==1,
       'original played phrase ' + key + ' lost/duplicated')
 report={'result':'PASS — EXACT WORKING FM793 JLFS GEOMETRY; PENDING HARDWARE APPROVAL',
   'identity':NEW,'parent_sha256':f.sha(parent),'candidate_sha256':f.sha(out),
   'app_bin_length_original_and_candidate':APP_LEN,
   'cfg_address_original_and_candidate':hex(CFG),
   'app_area_length_original_and_candidate':AREA_LEN,
   'OEM_vm_descriptor_original_and_candidate':rows['vm'],
   'protected_ufw_members_unchanged':True,
   'bootloader_bytes_unchanged':True,
   'original_A_B_C_audio_bit_exact_once_each':True,
   'post_link_authentic_audio_carry':True,
   'flash_changes':['app.bin contents','two JLFS header CRCs','UFW wrapper CRC and identity'],
   'repartitioned_sample_pool':False,
   'flash_writes_enabled':True,'flash_window':'0x97000..0x9AFFF projects 0/1 only','one_copy_active_swap_enabled':False,
   'physical_installation_approved':False,
   'trial_plan':'Audit exact candidate, confirm recovery; then controlled real hardware boot/ABC rehearsal'}
 return out,report

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args();root=a.repo.resolve()
 out=root/'hardware/ac791n/build/stagebe_link';out.mkdir(parents=True,exist_ok=True)
 parent=(root/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
 linked=(out/'StageBE_FM804_APP.bin').read_bytes()
 rpt=json.loads((out/'StageBE_Link_Report.json').read_text())
 need(rpt['result']=='LINK SUCCESS — HARDWARE CANDIDATE FOR REVIEW' and
      rpt['app_sha256']==f.sha(linked),'must use accepted real JieLi linked application')
 result,report=make(parent,linked)
 path=out/'FM1_BBoy_StageBE_FM-1_804_SAVE_REVIEW_ONLY.fwsc'
 path.write_bytes(result)
 (out/'StageBE_Package_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
 print('CANDIDATE FOR CONTROLLED FLASH AFTER REVIEW ONLY:',path)
if __name__=='__main__':main()
