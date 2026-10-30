#!/usr/bin/env python3
"""Stage AX: package single-active-copy ABC into protected 57-sector region.
ONLY an offline FWSC review package; no device access and NO installation approval.
"""
from __future__ import annotations
import argparse,hashlib,json,struct,zipfile,binascii,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stageao_readonly_decoder as dec
import stageao_package as pk

BASE_FW='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
BASE_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
PIN={
 'A':'621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205',
 'B':'c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86',
 'C':'6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0'}
OLD_OFFSETS={'A':0x17176,'B':0x29d76,'C':0x3c976}
SLOTS={'A':0x80000,'B':0x5a000,'C':0x6d000}
POOL_START=0x5a000;POOL_END=0x93000;SLOT_SIZE=0x13000
AUDIO_SIZE=76800;HEADER=1024;CFG_LENGTH=383;RESERVE=16384

def sha(x):return hashlib.sha256(x).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError('STOP Stage AX: '+msg)
def parse(data,version):
 old=dec.FW_VERSION
 try:dec.FW_VERSION=version;return dec.parse_ufw(data)
 finally:dec.FW_VERSION=old

def extract_original(ref):
 need(sha(ref)==BASE_SHA,'FM-1_793 reference SHA changed')
 _,logical,entries=parse(ref,'FM-1_793')
 plain=dec.decrypt_app_area(entries[0]['raw'])
 a=dec.jlfs_entry(plain,0x4020); c=dec.jlfs_entry(plain,0x4040)
 need(a['length']==0x8dfbc and c['length']==CFG_LENGTH,'legacy JLFS shape changed')
 app=plain[0x4120:0x4120+a['length']]
 sound={k:app[off:off+AUDIO_SIZE] for k,off in OLD_OFFSETS.items()}
 for k,v in sound.items():need(len(v)==AUDIO_SIZE and sha(v)==PIN[k],'original '+k+' sound SHA differs')
 cfg=plain[0x4000+c['offset']:0x4000+c['offset']+c['length']]
 need(pk.crc(cfg)==c['data_crc'],'original config CRC bad')
 vm=dec.jlfs_entry(plain,0x4060)
 need(vm['offset']==0x93000 and vm['length']==0x56000,'manufacturer VM descriptor changed')
 return entries,logical,plain,sound,cfg

def package(ref,app):
 entries,logical,original,sounds,cfg=extract_original(ref)
 need(0<len(app)<=POOL_START-0x4120-CFG_LENGTH-RESERVE,'linked app collides with 16KiB guard/first slot')
 need(app.count(b'FM-1_994')==2,'must have exactly two compiled identities')
 for k,raw in sounds.items():
  need(raw not in app,'duplicate embedded '+k+' survived in application')
 app=app.replace(b'FM-1_994',b'FM-1_801')
 image=bytearray(original)
 # Old audio/firmware is erased *in this offline image only*. The on-device
 # migration operation is NOT implemented and no VM/manufacturer sectors change.
 image[0x4120:POOL_END]=b'\xff'*(POOL_END-0x4120)
 app_end=0x4120+len(app);cfg_start=(app_end+3)&~3;cfg_end=cfg_start+len(cfg)
 need(cfg_end+RESERVE<=POOL_START,'final cfg and required reserve collide with B')
 image[0x4120:app_end]=app;image[cfg_start:cfg_end]=cfg
 for slot,base in SLOTS.items():
  audio=sounds[slot]
  head=struct.pack('<IIIII',0x31414D42,1,AUDIO_SIZE,binascii.crc32(audio)&0xffffffff,14400)
  image[base:base+len(head)]=head
  image[base+HEADER:base+HEADER+AUDIO_SIZE]=audio
  need(base%4096==0 and base+SLOT_SIZE<=POOL_END,'slot alignment/range')
 pk.row_update(image,0x4020,offset=0x120,length=len(app),data_crc=pk.crc(app))
 pk.row_update(image,0x4040,offset=cfg_start-0x4000,length=len(cfg),data_crc=pk.crc(cfg))
 pk.row_update(image,0x4000,length=cfg_end-0x4000,data_crc=pk.crc(image[0x4020:cfg_end]))
 pk.PRODUCT='FM-1_801'
 encoded=pk.encode_flash(image)
 out=pk.rewrap(ref,logical,encoded)
 _,_,new_entries=parse(out,'FM-1_801')
 final=dec.decrypt_app_area(new_entries[0]['raw'])
 need(final==bytes(image),'encrypted flash/decrypted XIP mismatch')
 top=dec.jlfs_entry(final,0x4000);a=dec.jlfs_entry(final,0x4020);c=dec.jlfs_entry(final,0x4040)
 need(a['length']==len(app) and a['data_crc']==pk.crc(app),'app checksum changed')
 need(c['data_crc']==pk.crc(cfg) and c['offset']==cfg_start-0x4000,'config checksum changed')
 need(top['data_crc']==pk.crc(final[0x4020:cfg_end]) and top['length']==cfg_end-0x4000,'app area CRC changed')
 need(final[:0x4000]==original[:0x4000],'boot region overwritten')
 need([r['raw'] for r in new_entries[1:]]==[r['raw'] for r in entries[1:]],'protected UFW members changed')
 for slot,base in SLOTS.items():
  l=struct.unpack_from('<IIIII',final,base)
  need(l==(0x31414D42,1,AUDIO_SIZE,binascii.crc32(sounds[slot])&0xffffffff,14400),'slot header '+slot)
  v=final[base+HEADER:base+HEADER+AUDIO_SIZE]
  need(sha(v)==PIN[slot],'slot audio hash '+slot)
  need(final[base+20:base+HEADER]==b'\xff'*(HEADER-20),'slot metadata padding '+slot)
  need(final[base+HEADER+AUDIO_SIZE:base+SLOT_SIZE]==b'\xff'*(SLOT_SIZE-HEADER-AUDIO_SIZE),'slot sector padding '+slot)
 # Mutating any ONE sample must leave application and app_area CRC identical.
 for base in SLOTS.values():
  altered=bytearray(final);altered[base+HEADER+7]^=0x01
  need(pk.crc(altered[0x4020:cfg_end])==top['data_crc'],'sample appears inside app-area checksum')
 return out,{'result':'PASS — REVIEW IMAGE ONLY: NEVER FLASH','identity':'FM-1_801',
   'app_bytes':len(app),'app_end':hex(app_end),'cfg_end':hex(cfg_end),
   'spare_before_pool':POOL_START-cfg_end,'required_reserve':RESERVE,
   'one_copy_phrase_layout':{k:{'sector_start':hex(v),'audio_start':hex(v+HEADER),
      'sector_end_exclusive':hex(v+SLOT_SIZE),'sha256':PIN[k]} for k,v in SLOTS.items()},
   'sample_copies_in_application':0,'total_phrase_bytes_in_pool':3*AUDIO_SIZE,
   'total_phrase_flash_sectors':57,'sample_pool_start':hex(POOL_START),'sample_pool_end_exclusive':hex(POOL_END),
   'manufacturer_vm_unchanged':True,'boot_region_unchanged':True,
   'outer_ufw_protected_members_unchanged':True,'sample_crc_separate_from_app_crc':True,
   'source_firmware_sha256':sha(ref),'result_firmware_sha256':sha(out),
   'live_swap_enabled':False,'boot_quarantine_ms':5000,'hardware_installation_approved':False,
   'warning':'Boot quarantine does NOT solve or prove the changed JLFS layout. FM-1_795 boot failure remains unexplained. NEVER FLASH WITHOUT EXPLICIT REVIEW.'}

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'));a=p.parse_args()
 root=a.repo.resolve();out=root/'hardware/ac791n/build/stageax_link'
 bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
 need(bundle.is_file(),'FM-1_793 authenticated review bundle missing in Downloads')
 with zipfile.ZipFile(bundle) as z:
  need(z.testzip() is None,'invalid source bundle');ref=z.read(BASE_FW)
 link=json.loads((out/'StageAX_Link_Report.json').read_text())
 need(link.get('result')=='LINK SUCCESS — REVIEW ONLY' and link.get('identity')=='FM-1_801',
      'actual Stage AX cross-link report missing or unsuccessful')
 app=(out/'StageAX_FM801_APP_REVIEW_ONLY.bin').read_bytes()
 need(sha(app)==link['app_sha256'] and len(app)==link['app_bytes'],
      'actual Stage AX compiler output not pinned to linked report')
 fw,report=package(ref,app)
 report['parent_app_bytes']=link['parent_app_bytes']
 report['change_from_stageaw_bytes']=link['change_from_stageaw_bytes']
 report['margin_above_16KiB_reserve']=link['margin_above_16KiB_reserve']
 report['compiled_objects']=link['compiled_objects']
 report['wire_receiver']='one ABC BBX1 adapter; 0x10..0x15 transfers locked, 0x16..0x18 read-only'
 report['live_swap_enabled']=False
 report['device_flash_approved']=False
 target=out/'FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc'
 target.write_bytes(fw)
 (out/'StageAX_Package_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2));print('REVIEW IMAGE — NO FLASH:',target)
if __name__=='__main__':main()
