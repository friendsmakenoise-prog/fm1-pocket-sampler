#!/usr/bin/env python3
"""Stage AY: EXACT JLFS geometry-preserving boot-isolation package.

Input: authenticated FM-1_801 package, actual FM-1_802 linked code from Mac.
Change only app.bin bytes, two app-related CRCs, UFW CRC wrapper and identity.
Preserve every offset/length, cfg_tool, A/B/C sectors, boot region and VM.
"""
from __future__ import annotations
import argparse,json,hashlib,zipfile,struct,sys
from pathlib import Path
import stageay_fwsc as f

PARENT_FW_SHA='4ad8d1eec8fb8d2e7569efdf03bea5c6c5a06c107cc37279579b0e210e5a28dd'
PARENT_APP_SHA='5edfdeb5b4399e9fcf91fb2c3e4c9638bcdb952a0a047494f39048bfe7e87189'
OLD_VERSION='FM-1_801';NEW_VERSION='FM-1_802'
APP_START=0x4120;APP_LENGTH=333284;CFG_START=0x55704;CFG_LEN=383
POOL=0x5a000;END=0x93000
AUDIO_HASHES={
 'A':'621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205',
 'B':'c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86',
 'C':'6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0'
}
SLOTS={'A':0x80000,'B':0x5a000,'C':0x6d000}

def need(x,m):f.require(x,m)
def parse_rows(p):return {k:f.jlfs(p,off) for k,off in
 [('area',0x4000),('app',0x4020),('cfg',0x4040),('vm',0x4060)]}

def verify_audio(p):
 import binascii
 for k,off in SLOTS.items():
  mg,ver,size,expected,rate=struct.unpack_from('<IIIII',p,off)
  need((mg,ver,size,rate)==(0x31414d42,1,76800,14400),'Sample '+k+' header')
  raw=p[off+1024:off+1024+size]
  need(f.sha(raw)==AUDIO_HASHES[k] and (binascii.crc32(raw)&0xffffffff)==expected,
       'Sample '+k+' audio/CRC')

def package(parent,linked):
 need(f.sha(parent)==PARENT_FW_SHA,'must use exact independently reviewed FM-1_801 FWSC')
 logical,items=f.parse(parent,OLD_VERSION)
 prior=f.decrypt_flash(items[0]['raw']);rows=parse_rows(prior)
 need(rows['area']['length']==333955 and rows['app']['offset']==0x120 and
      rows['app']['length']==APP_LENGTH and rows['cfg']['offset']==CFG_START-0x4000 and
      rows['cfg']['length']==CFG_LEN and rows['vm']['offset']==0x93000,
      'pinned FM-1_801 JLFS geometry changed')
 need(rows['cfg']['name']=='cfg_tool.bin' and rows['app']['name']=='app.bin','JLFS names changed')
 need(f.crc(prior[APP_START:APP_START+APP_LENGTH])==rows['app']['data_crc'],'parent app CRC')
 need(f.crc(prior[0x4020:CFG_START+CFG_LEN])==rows['area']['data_crc'],'parent area CRC')
 verify_audio(prior)
 need(len(linked)<=APP_LENGTH and linked[:4]==bytes.fromhex('04818000'),
      'linked app too large or boot entry not expected')
 need(linked.count(b'FM-1_994')==2,'compiled identity count must be exactly two')
 need(linked.count(b'STAGEAY802-NO-SAMPLE-XIP-READS')==1 and
      b'STAGEAY802-NO-PHYSICAL-WRITES' in linked,'linked review-only locks missing')
 for k in SLOTS:
  need(prior[SLOTS[k]+1024:SLOTS[k]+1024+76800] not in linked,'embedded audio '+k+' returned')
 app=linked.replace(b'FM-1_994',NEW_VERSION.encode())
 app+=b'\xff'*(APP_LENGTH-len(app))
 # CRITICAL: unlike historical packages, app.bin JLFS LENGTH IS NOT SHRUNK.
 new=bytearray(prior)
 new[APP_START:APP_START+APP_LENGTH]=app
 f.set_jlfs_crc(new,0x4020,app)
 f.set_jlfs_crc(new,0x4000,new[0x4020:CFG_START+CFG_LEN])
 for pos in (0x4000,0x4020,0x4040,0x4060):
  need(f.jlfs(new,pos)['offset']==f.jlfs(prior,pos)['offset'] and
       f.jlfs(new,pos)['length']==f.jlfs(prior,pos)['length'],
       'JLFS metadata offset or length changed: '+hex(pos))
 need(new[:0x4000]==prior[:0x4000],'protected boot bytes modified')
 need(new[CFG_START:]==prior[CFG_START:],'cfg, reserve, sample, OEM VM data MUST be byte-identical')
 need(new[0x4004:0x4020]==prior[0x4004:0x4020] and
      new[0x4024:APP_START]==prior[0x4024:APP_START],
      'non-CRC JLFS metadata, cfg/VM descriptor, or directory padding modified')
 verify_audio(new)
 result=f.rewrap(parent,logical,f.encrypt_flash(bytes(new)),NEW_VERSION)
 _,item2=f.parse(result,NEW_VERSION)
 final=f.decrypt_flash(item2[0]['raw'])
 need(final==bytes(new),'FWSC encrypted round-trip mismatch')
 need([x['raw'] for x in item2[1:]]==[x['raw'] for x in items[1:]],'protected UFW member changed')
 need(final[CFG_START:]==prior[CFG_START:],'protected post-config bytes altered')
 # Binary diff is restricted to: JLFS data/header checksums and app.bin.
 differences=[i for i,(x,y) in enumerate(zip(prior,final)) if x!=y]
 need(all(0x4000<=i<0x4004 or 0x4020<=i<0x4024 or
          APP_START<=i<APP_START+APP_LENGTH for i in differences),
      'unexpected plaintext flash change outside app and CRC metadata')
 need(f.jlfs(final,0x4000)['length']==f.jlfs(prior,0x4000)['length'],
      'top area length drift')
 need(f.crc(final[APP_START:APP_START+APP_LENGTH])==f.jlfs(final,0x4020)['data_crc'],
      'final app CRC failed')
 need(f.crc(final[0x4020:CFG_START+CFG_LEN])==f.jlfs(final,0x4000)['data_crc'],
      'final JLFS top CRC failed')
 report={'result':'PASS — BOOT ISOLATION COMPARATIVE PACKAGE; DO NOT FLASH',
  'identity':NEW_VERSION,'parent_identity':OLD_VERSION,
  'parent_sha256':f.sha(parent),'candidate_sha256':f.sha(result),
  'linked_app_bytes':len(linked),'JLFS_app_bin_length_parent':APP_LENGTH,
  'JLFS_app_bin_length_candidate':APP_LENGTH,
  'JLFS_area_length_both':333955,'cfg_physical_address_both':hex(CFG_START),
  'flash_plaintext_diff_count':len(differences),
  'diff_spans':['JLFS app / top CRC16 metadata','app.bin bytes only'],
  'samples_ABC_unchanged':True,'single_copy_audio_unchanged':True,
  'protected_boot_region_unchanged':True,'VM_descriptor_unchanged':True,
  'OTA_members_unchanged':True,'new_code_can_read_sample_XIP':False,
  'sample_playback':'FORCED SILENT — diagnosis only; synth/drum code retained',
  'flash_writes_enabled':False,'hardware_installation_approved':False,
  'purpose':'Disentangle FM801 sample XIP/CRC code from identical repartitioned JLFS geometry',
  'outcome_interpretation':'A later authorised boot test is required. OFFLINE PASS DOES NOT PROVE BOOT.'}
 return result,report

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 root=a.repo.resolve();out=root/'hardware/ac791n/build/stageay_link';out.mkdir(parents=True,exist_ok=True)
 parent=root/'hardware/ac791n/build/stageax_link/FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc'
 need(parent.is_file(),'FM801 package absent; run Stage AX first')
 linked=out/'StageAY_FM802_APP_REVIEW_ONLY.bin'
 report=json.loads((out/'StageAY_Link_Report.json').read_text())
 need(report.get('result')=='LINK SUCCESS — BOOT ISOLATION REVIEW ONLY','Stage AY JieLi link did not pass')
 app=linked.read_bytes()
 need(f.sha(app)==report['app_sha256'],'app SHA differs from JieLi link')
 fw,r=package(parent.read_bytes(),app)
 target=out/'FM1_BBoy_StageAY_FM-1_802_BOOT_ISOLATION_DO_NOT_FLASH.fwsc'
 target.write_bytes(fw)
 (out/'StageAY_Package_Report.json').write_text(json.dumps(r,indent=2)+'\n')
 print(json.dumps(r,indent=2))
 print('STAGE AY: REVIEW IMAGE ONLY — ABSOLUTELY DO NOT FLASH:',target)
if __name__=='__main__':main()
