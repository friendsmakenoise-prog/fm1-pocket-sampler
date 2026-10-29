#!/usr/bin/env python3
"""Stage AO: package a *read-only* JieLi link with an XIP validated Sample A.

Host-side only. This is not a NOR writer, and the FWSC it emits is REVIEW ONLY.
Per-source app+cfg checksums end before the sector-aligned slot at 0x80000.
Preserves stock boot code, protected directory entries, other UFW members.
"""
from __future__ import annotations
import argparse,hashlib,struct,sys,zipfile,json,binascii
from pathlib import Path
import stageao_readonly_decoder as f
SRC_FW_NAME='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
SRC_FW_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
PIN_A_SHA='621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205'
PIN_AN_SHA='b41a15030f2582eb121412c10feb60d954dbd9e22ee780ca344ae57dcc60df0c'
SLOT_START=0x80000;SLOT_END=0x93000;A_START=0x80400;A_LENGTH=76800;HEAD=1024
PRODUCT='FM-1_794';OLD_PRODUCT='FM-1_994'

def fail(x,msg):
 if not x:raise ValueError('STOP: Stage AO '+msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def crc(b):return binascii.crc_hqx(b,0)
def row_update(region,pos,*,offset=None,length=None,data_crc=None):
 r=bytearray(region[pos:pos+32]);fail(len(r)==32,'JLFS row bounds')
 if offset is not None:struct.pack_into('<I',r,4,offset)
 if length is not None:struct.pack_into('<I',r,8,length)
 if data_crc is not None:struct.pack_into('<H',r,2,data_crc)
 struct.pack_into('<H',r,0,crc(r[2:]))
 region[pos:pos+32]=r

def encode_flash(dec):
 fail(len(dec)==0x93000,'unexpected flash extent')
 enc=bytearray(dec)
 for off in range(0x4000,len(enc),32):
  enc[off:off+32]=f.xor_lfsr(dec[off:off+32], f.CHIP_KEY ^ ((off-0x4000)>>2))
 return bytes(enc)

def rewrap(original,logical,new_flash):
 item=bytearray(logical)
 row=bytearray(f.xor_lfsr(item[64:144],0xffff))
 base=struct.unpack_from('<I',row,8)[0];size=struct.unpack_from('<I',row,12)[0]
 fail(size==len(new_flash) and base+size<=len(item),'flash member offset or size')
 item[base:base+size]=new_flash
 struct.pack_into('<H',row,4,crc(new_flash))
 item[64:144]=f.xor_lfsr(row,0xffff)
 hdr=bytearray(f.xor_lfsr(item[:64],0xffff))
 struct.pack_into('<H',hdr,2,crc(item[64:64+8*80]))
 struct.pack_into('<H',hdr,0,crc(hdr[2:]))
 item[:64]=f.xor_lfsr(hdr,0xffff)
 fail(len(item)==len(logical),'logical wrapper size changed')
 fw=bytearray(original)
 for i in range(20):fw[i*48:i*48+47]=item[i*47:(i+1)*47]
 fw[960:]=item[940:]
 for i,c in enumerate(PRODUCT):fw[i*48+47]=(ord(c)+i+1)&255
 return bytes(fw)

def package(base_fw, linked_app, sample_a, *, allow_fixture=False):
 fail(sha(base_fw)==SRC_FW_SHA,'reference firmware hash mismatch')
 fail(len(sample_a)==A_LENGTH and sha(sample_a)==PIN_A_SHA,'original seed A is not exact')
 fail(0<len(linked_app)<=0x80000-0x4120-16384,'app exceeds reserved 16KiB safety margin')
 # The original compiled linker produces FM-1_994 in exactly two captions.
 # The Beta905 historical packager changed those captions to FM-1_793 post-link.
 # This review package instead promotes those two compiled captions to FM-1_794.
 # Keep the linked routing marker and every unrelated byte unchanged.
 if allow_fixture:
  assert linked_app.count(OLD_PRODUCT.encode())==2
 else:fail(linked_app.count(OLD_PRODUCT.encode())==2 and b'FM-1_793' not in linked_app,
           'expected exactly two compiled FM-1_994 identity captions, no FM-1_793')
 app=linked_app.replace(OLD_PRODUCT.encode(),PRODUCT.encode())
 fail(len(app)==len(linked_app),'identity replacement altered length')
 _,old_logical,old_e=f.parse_ufw(base_fw)
 priorflash=old_e[0]['raw'];dec=f.decrypt_app_area(priorflash)
 old_app=f.jlfs_entry(dec,0x4020);old_cfg=f.jlfs_entry(dec,0x4040);old_vm=f.jlfs_entry(dec,0x4060)
 fail(old_app['length']==0x8dfbc and old_cfg['length']==383,'pinned JLFS geometry mismatch')
 fail(old_vm['offset']==0x93000 and old_vm['length']==0x56000,'manufacturer VM changed')
 oldcfg=dec[0x4000+old_cfg['offset']:0x4000+old_cfg['offset']+old_cfg['length']]
 fail(crc(oldcfg)==old_cfg['data_crc'],'original cfg CRC mismatch')
 area=bytearray(dec)
 # Wipe ORIGINAL app/cfg payload before writing relocated files; no old audio bank copy.
 area[0x4120:0x93000]=b'\xff'*(0x93000-0x4120)
 app_start=0x4120;app_end=app_start+len(app)
 cfg_start=(app_end+3)&~3; cfg_end=cfg_start+len(oldcfg)
 fail(cfg_end<=SLOT_START-16384,'app/cfg layout fails protected 16KiB guard')
 area[app_start:app_end]=app
 area[cfg_start:cfg_end]=oldcfg
 # Slot plaintext header must be inside encrypted flash region, not app.bin CRC.
 head=struct.pack('<IIIII',0x31414d42,1,A_LENGTH,binascii.crc32(sample_a)&0xffffffff,14400)
 area[SLOT_START:SLOT_START+len(head)]=head
 area[A_START:A_START+A_LENGTH]=sample_a
 # ALLOCATIONS ARE RELATIVE TO 0x4000 IN JLFS.
 # top row length is the new end of cfg area RELATIVE to 0x4000.
 area_rel_end=cfg_end-0x4000
 row_update(area,0x4020,offset=0x120,length=len(app),data_crc=crc(app))
 row_update(area,0x4040,offset=cfg_start-0x4000,length=len(oldcfg),data_crc=crc(oldcfg))
 row_update(area,0x4000,length=area_rel_end,data_crc=crc(area[0x4020:cfg_end]))
 new_flash=encode_flash(area)
 pkg=rewrap(base_fw,old_logical,new_flash)
 # Invariants independently parse wrapper + decrypted JLFS after update.
 saved_version=f.FW_VERSION
 try:
  f.FW_VERSION=PRODUCT
  _,logical,entries=f.parse_ufw(pkg)
 finally:
  f.FW_VERSION=saved_version
 dec2=f.decrypt_app_area(entries[0]['raw'])
 fail(dec2==bytes(area),'SFC encoding/roundtrip error')
 for row in [0x4000,0x4020,0x4040]: f.jlfs_entry(dec2,row)
 top=f.jlfs_entry(dec2,0x4000);a=f.jlfs_entry(dec2,0x4020);c=f.jlfs_entry(dec2,0x4040)
 fail(top['length']==cfg_end-0x4000 and top['data_crc']==crc(dec2[0x4020:cfg_end]),'top CRC includes sample slot or incorrect')
 fail(a['length']==len(app) and a['data_crc']==crc(dec2[app_start:app_end]),'new application CRC mismatch')
 fail(c['length']==len(oldcfg) and c['offset']==cfg_start-0x4000 and c['data_crc']==crc(oldcfg),'moved cfg mismatch')
 fail(dec2[A_START:A_START+A_LENGTH]==sample_a,'Sample A decrypt failed')
 fail(struct.unpack_from('<IIIII',dec2,SLOT_START)==(0x31414d42,1,A_LENGTH,binascii.crc32(sample_a)&0xffffffff,14400),'Sample A header failed')
 fail(dec2[SLOT_END:]==b'','slot crosses VM boundary')
 fail(entries[0]['raw'][:0x4000]==priorflash[:0x4000],'boot region changed')
 fail([x['raw'] for x in entries[1:]]==[x['raw'] for x in old_e[1:]],'protected UFW member changed')
 # Top (app_area) CRC must not depend on any byte in physical slot. Control below.
 altered=bytearray(dec2);altered[A_START+222]^=1
 fail(crc(altered[0x4020:cfg_end])==top['data_crc'],'slot mutation changes app_area CRC')
 return pkg,{'identity':PRODUCT,'compiled_app_bytes':len(app),'app_end_physical':hex(app_end),
  'cfg_start_physical':hex(cfg_start),'cfg_end_physical':hex(cfg_end),'app_area_end_physical':hex(cfg_end),
  'slot_physical':f'0x{SLOT_START:05X}..0x{SLOT_END-1:05X}',
  'audio_xip_physical':hex(A_START),'sample_a_sha256':sha(sample_a),
  'pkg_sha256':sha(pkg),'app_crc16':f'{crc(app):04X}',
  'app_area_crc16':f'{top["data_crc"]:04X}','cfg_crc16':f'{crc(oldcfg):04X}',
  'firmware_review_only':True,'flash_write_enabled':False,
  'limitations':'Not approved for installation; firmware updater assumptions, physical sample XIP and relocation unverified'}

def main():
 p=argparse.ArgumentParser();p.add_argument('--bundle',required=True,type=Path);p.add_argument('--linked-app',required=True,type=Path);p.add_argument('--sample-a',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path);a=p.parse_args()
 with zipfile.ZipFile(a.bundle) as z:
  fail(z.testzip() is None,'input bundle CRC');fw=z.read(SRC_FW_NAME)
 app=a.linked_app.read_bytes();audio=a.sample_a.read_bytes()
 output,report=package(fw,app,audio)
 a.output_dir.mkdir(parents=True,exist_ok=True)
 name=a.output_dir/'FM1_BBoy_StageAO_FM-1_794_SAMPLE_A_BOOT_REVIEW_ONLY.fwsc'
 name.write_bytes(output)
 (a.output_dir/'StageAO_Package_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print('STAGE AO PACKAGE: SUCCESS (REVIEW ONLY; NO FLASHING APPROVAL)')
 print(json.dumps(report,indent=2))
 print('FIRMWARE FILE:',name)
if __name__=='__main__':main()
