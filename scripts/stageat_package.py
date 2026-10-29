#!/usr/bin/env python3
"""Stage AT: package new JieLi app and preserve exact validated A/B/C audio.
Read-only firmware creation; never interfaces with device.
"""
from __future__ import annotations
import argparse,sys,hashlib,json,zipfile,binascii,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stageao_package as pk
import stageao_readonly_decoder as dec

SRCFW='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
BASE_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
PINS={'A':'621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205',
      'B':'c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86',
      'C':'6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0'}
OFFSETS={'B':0x29d76,'C':0x3c976};SIZE=76800

def sha(x):return hashlib.sha256(x).hexdigest()
def need(ok,s):
 if not ok:raise ValueError('STOP Stage AT: '+s)
def parse(raw,version):
 old=dec.FW_VERSION
 try:
  dec.FW_VERSION=version;return dec.parse_ufw(raw)
 finally:dec.FW_VERSION=old

def build(bundle,app,audio):
 with zipfile.ZipFile(bundle) as z:
  need(z.testzip() is None,'bad Beta905 archive')
  original=z.read(SRCFW);compiled=z.read('bboy_beta43.bin')
 need(sha(original)==BASE_SHA,'reference FM-1_793 altered')
 _,_,old_entries=parse(original,'FM-1_793');orig=dec.decrypt_app_area(old_entries[0]['raw'])
 app0=dec.jlfs_entry(orig,0x4020);oldapp=orig[0x4120:0x4120+app0['length']]
 sound={ch:oldapp[start:start+SIZE] for ch,start in OFFSETS.items()}
 for ch in 'BC':need(sha(sound[ch])==PINS[ch],'original '+ch+' hash mismatch')
 need(sha(audio)==PINS['A'],'Sample A seed differs from authenticated package')
 # Produce a package with a known reviewed JLFS layout. NOTE: this repacker
 # does NOT establish the real ROM updater's repartition compatibility.
 pk.PRODUCT='FM-1_797';pk.OLD_PRODUCT='FM-1_994'
 pkg,_=pk.package(original,app,audio)
 _,logical,entries=parse(pkg,'FM-1_797');flash=entries[0]['raw']
 plain=bytearray(dec.decrypt_app_area(flash))
 ar=dec.jlfs_entry(plain,0x4020);top=dec.jlfs_entry(plain,0x4000)
 oldsource={ch:compiled[OFFSETS[ch]:OFFSETS[ch]+SIZE] for ch in 'BC'}
 positions={}
 for ch in 'BC':
  blob=oldsource[ch];start=bytes(plain[0x4120:0x4120+ar['length']]).find(blob)
  need(len(blob)==SIZE and start>=0,'compiled '+ch+' absent in new linker output')
  need(bytes(plain[0x4120:0x4120+ar['length']]).find(blob,start+1)<0,'compiled '+ch+' duplicated')
  positions[ch]=start;plain[0x4120+start:0x4120+start+SIZE]=sound[ch]
 need(positions['C']==positions['B']+SIZE,'B/C are no longer adjacent')
 end=0x4000+top['length']
 pk.row_update(plain,0x4020,data_crc=pk.crc(plain[0x4120:0x4120+ar['length']]))
 pk.row_update(plain,0x4000,data_crc=pk.crc(plain[0x4020:end]))
 out=pk.rewrap(pkg,logical,pk.encode_flash(plain))
 _,_,final_entries=parse(out,'FM-1_797');final=dec.decrypt_app_area(final_entries[0]['raw'])
 need(final==plain,'roundtrip encrypt/decrypt mismatch')
 need(sha(final[0x80400:0x93000])==PINS['A'],'sample A partition changed')
 need(all(sha(final[0x4120+positions[ch]:0x4120+positions[ch]+SIZE])==PINS[ch] for ch in 'BC'),'B/C sound mismatch')
 need(pk.crc(final[0x4020:end])==dec.jlfs_entry(final,0x4000)['data_crc'],'JLFS app area checksum')
 need(pk.crc(final[0x4120:0x4120+ar['length']])==dec.jlfs_entry(final,0x4020)['data_crc'],'JLFS app checksum')
 need(final_entries[0]['raw'][:0x4000]==old_entries[0]['raw'][:0x4000],'boot partition changed')
 need([x['raw'] for x in final_entries[1:]]==[x['raw'] for x in old_entries[1:]],'protected outer firmware changed')
 # Demonstrate that a sample mutation does not affect application-area CRC.
 mut=bytearray(final);mut[0x81000]^=1
 need(pk.crc(mut[0x4020:end])==dec.jlfs_entry(final,0x4000)['data_crc'],'sample byte affects app-area checksum')
 report={'result':'PASS — PACKAGED REVIEW IMAGE ONLY','identity':'FM-1_797','package_sha256':sha(out),
    'bytes':len(out),'samples_sha256':PINS,'bc_link_offsets':{k:hex(v) for k,v in positions.items()},
    'app_bytes':ar['length'],'application_ends':hex(0x4120+ar['length']),
    'app_area_ends':hex(end),'sample_a_physical':'0x80000..0x92fff',
    'protected_boot_and_nonflash_members':'unchanged','sample_crc_separate_from_app_crc':True,
    'device_write_enabled':False,'device_flash_approved':False,
    'remaining':'Physical boot and XIP verification, project backup authority, updater storage preservation, NOR adapter execution and recovery'}
 return out,report

def main():
 a=argparse.ArgumentParser();a.add_argument('--repo',type=Path,default=Path('.'));a=a.parse_args()
 root=a.repo.resolve();out=root/'hardware/ac791n/build/stageat_link'
 with zipfile.ZipFile(Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip') as z:
  old=z.read(SRCFW)
 _,_,entries=parse(old,'FM-1_793');plain=dec.decrypt_app_area(entries[0]['raw'])
 audio=plain[0x4120+0x17176:0x4120+0x17176+SIZE]
 fw,report=build(Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip',
                  (out/'StageAT_FM797_APP_REVIEW_ONLY.bin').read_bytes(),audio)
 # Check that the immediately preceding review-only package retains exactly the same
 # physical Sample A slot and protected non-firmware payloads.
 previous=root/'hardware/ac791n/build/stagear_link/FM1_BBoy_StageAR_FM-1_796_REVIEW_ONLY.fwsc'
 need(previous.is_file(),'pinned Stage AR package missing')
 old_raw=previous.read_bytes()
 need(sha(old_raw)=='edd6cc204e4156d599e9b5a44dcaca954c7c1b7d544f0a9d38aee76fd1bdb600','Stage AR parent firmware differs from independently audited SHA')
 _,_,prior_entries=parse(old_raw,'FM-1_796')
 _,_,new_entries=parse(fw,'FM-1_797')
 prior_plain=dec.decrypt_app_area(prior_entries[0]['raw'])
 new_plain=dec.decrypt_app_area(new_entries[0]['raw'])
 need(new_plain[0x80000:0x93000]==prior_plain[0x80000:0x93000],'Sample A 19-sector slot changed')
 need([e['raw'] for e in new_entries[1:]]==[e['raw'] for e in prior_entries[1:]],'protected UFW members changed')
 report['parent_firmware_sha256']=sha(old_raw)
 report['stageat_status_opcode']='0x16 A CRC; 0x17 ABC capability; both read-only'
 report['stageat_write_gate']='LOCKED (compiled 0)'
 report['device_flash_approved']=False
 report['new_feature']='ABC presence/capability reply, no writer permission'
 dst=out/'FM1_BBoy_StageAT_FM-1_797_REVIEW_ONLY.fwsc';dst.write_bytes(fw)
 (out/'StageAT_Package_Report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2));print('REVIEW ONLY:',dst)
if __name__=='__main__':main()
