#!/usr/bin/env python3
"""Offline proof of actual JLFS overlap and CRC coupling, fail closed."""
from __future__ import annotations
import json,hashlib,zipfile,argparse
from pathlib import Path
import stageay_fwsc as f
from stageay_package import PARENT_FW_SHA,CFG_START,CFG_LEN,POOL,END,APP_START,APP_LENGTH

KNOWN793='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
NAME793='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'

def inspect_fw(data,version):
 _,entries=f.parse(data,version);plain=f.decrypt_flash(entries[0]['raw'])
 rows={k:f.jlfs(plain,p) for k,p in [('top',0x4000),('app',0x4020),('cfg',0x4040),('vm',0x4060)]}
 cfg_at=0x4000+rows['cfg']['offset'];cfg_end=cfg_at+rows['cfg']['length']
 f.require(f.crc(plain[0x4020:0x4000+rows['top']['length']])==rows['top']['data_crc'],
           'top CRC '+version)
 f.require(f.crc(plain[0x4000+rows['app']['offset']:0x4000+rows['app']['offset']+rows['app']['length']])==rows['app']['data_crc'],
           'app CRC '+version)
 f.require(f.crc(plain[cfg_at:cfg_end])==rows['cfg']['data_crc'],'cfg CRC '+version)
 return plain,rows,cfg_at,cfg_end

def analyze(ref,ax):
 f.require(f.sha(ref)==KNOWN793,'authenticated FM793 reference only')
 f.require(f.sha(ax)==PARENT_FW_SHA,'authenticated FM801 reference only')
 old,br,bstart,bend=inspect_fw(ref,'FM-1_793')
 new,nr,nstart,nend=inspect_fw(ax,'FM-1_801')
 f.require(nstart==CFG_START and nr['cfg']['length']==CFG_LEN,'FM801 cfg geometry')
 f.require(br['vm']['offset']==nr['vm']['offset']==0x93000,'VM boundary')
 f.require(old[:0x4000]==new[:0x4000],'boot region differed')
 f.require(old[bstart:bend]==new[nstart:nend],'cfg bytes not identical')
 f.require(bstart==0x920dc,'known-good physical cfg moved unexpectedly')
 # Original cfg lives inside the 19th current A slot sector, 0x92000..0x92fff.
 legacy_cfg_sector=bstart&~4095
 f.require(POOL<=legacy_cfg_sector<END,'legacy cfg does not overlap current pool')
 f.require(legacy_cfg_sector==0x92000,'unexpected fixed config sector')
 # Original top checksum includes A/B/C pool; a torn program or partial erase
 # can cause top checksum to differ BEFORE the sample CRC commit is complete.
 affected=bytearray(old)
 affected[0x80400+17]^=0x01
 original_crc=br['top']['data_crc']
 changed=f.crc(affected[0x4020:0x4000+br['top']['length']])
 f.require(original_crc!=changed,'legacy top CRC unexpectedly unaffected by sample mutation')
 shifted_pool_start=END-57*4096-4096 # 57 dedicated sample sectors plus reserved config sector
 f.require(shifted_pool_start==0x59000,'shifted partition geometry changed')
 current_code_end=APP_START+APP_LENGTH
 clearance=shifted_pool_start-(current_code_end+CFG_LEN)
 # That hypothetical re-layout would leave less than 16KiB by almost 2KB.
 f.require(clearance<16384,'unexpected clearance for preserved original config')
 output={
  'result':'PASS — CRITICAL BOOT/ERASE CONSTRAINTS PROVED OFFLINE; NO FLASH',
  'working_793':{'app_area_len':br['top']['length'],'cfg_physical':hex(bstart),
                 'cfg_sector':hex(legacy_cfg_sector),'cfg_end':hex(bend)},
  'experimental_801':{'app_area_len':nr['top']['length'],'cfg_physical':hex(nstart),
                      'cfg_end':hex(nend),'one_copy_pool':f'{hex(POOL)}..{hex(END)}'},
  'why_naive_restore_is_unsafe':[
    'Restoring the original cfg at 0x920DC while retaining current 0x5A000..0x92FFF one-copy pool overlaps the Sample A erase sector',
    'Restoring original app_area_head length covers mutable sample bytes; a single interrupted NOR write changes the boot-relevant top CRC16',
    'Moving the 57 sample sectors down 4KiB would put the 16KiB code reserve under pressure and still leave samples within original CRC domain'
  ],
  'legacy_app_area_crc16_before':hex(original_crc),
  'legacy_app_area_crc16_after_single_audio_byte_mutation':hex(changed),
  'legacy_crc_changes_on_sample_write':True,
  'hypothetical_cfg_preserving_sample_pool_start':hex(shifted_pool_start),
  'hypothetical_code_to_sample_clearance_using_801_app_bytes':clearance,
  'minimum_required_code_reserve':16384,
  'boot_fix_proved':False,'device_installation_approved':False,
  'engineering_decision':'Do not restore legacy cfg placement/CRC length by sacrificing erase isolation. Use matched-geometry code-path isolation and an owner-authorised boot-only trial before enabling writes.'}
 return output

def main():
 a=argparse.ArgumentParser();a.add_argument('--repo',type=Path,default=Path('.'));arg=a.parse_args()
 root=arg.repo.resolve()
 bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
 if not bundle.is_file():bundle=root/'Beta905_FM793_Audio_Route_Review_Bundle.zip'
 f.require(bundle.is_file(),'authentic FM793 ZIP required in Downloads or repo root')
 with zipfile.ZipFile(bundle) as z: ref=z.read(NAME793)
 parent=root/'hardware/ac791n/build/stageax_link/FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc'
 r=analyze(ref,parent.read_bytes())
 out=root/'hardware/ac791n/build/stageay_link';out.mkdir(parents=True,exist_ok=True)
 (out/'StageAY_Boot_Risk_Decision.json').write_text(json.dumps(r,indent=2)+'\n')
 print(json.dumps(r,indent=2))
if __name__=='__main__':main()
