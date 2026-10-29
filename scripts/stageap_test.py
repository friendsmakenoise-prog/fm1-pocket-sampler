#!/usr/bin/env python3
"""Stage AP: direct Companion BBX1 wire -> real Stage AM C code -> simulated NOR.
Checks exact REVIEW-ONLY FM-1_794 FWSC package; does NOT connect to a device.
Actual production USB/SFC adapter and playback validity integration remain absent.
"""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,subprocess,sys,zipfile,zlib
from pathlib import Path

PIN_FW='486a496ec41599f048466fbfc6053b8337fd3b3ab6b1c5532e13552d5eb9c192'
PIN_A='621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205'
PIN_B='c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86'
PIN_C='6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0'
PIN_PROTOCOL='493c5058dc3a5c6b3754de6e4cc70df23ffdaa36fe9d52e0c870f411f0eedb67'
PIN_SLOT='54d15eca926127a1606621a56fc3c6bc4b0d1e17b4a49adcebe70a8a066cef93'
PIN_BBX='971f0f73a95a467089d80bd8d7c692b94961b83548c142701b9d6ac2b72a13ed'
SIZE=76800

def sha(v):return hashlib.sha256(v).hexdigest()
def ensure(p,m):
 if not p:raise AssertionError('STOP: Stage AP '+m)

def find_fw(repo):
 files=(repo/'hardware/ac791n/build/stageao_link/FM1_BBoy_StageAO_FIX2_FM-1_794_REVIEW_ONLY.fwsc',
        Path.home()/'Downloads/FM1_BBoy_StageAO_FIX2_FM-1_794_REVIEW_ONLY.fwsc',
        repo/'tests/stageAP/fixtures/FM1_BBoy_StageAO_FIX2_FM-1_794_REVIEW_ONLY.fwsc')
 for p in files:
  if p.is_file() and sha(p.read_bytes())==PIN_FW:return p
 raise FileNotFoundError('Corrected FM-1_794 FWSC not found or incorrect hash in Stage AO build, Downloads, or Stage AP fixture. Do not use uncorrected AO firmware.')

def checked_package(repo):
 p=find_fw(repo)
 sys.path.insert(0,str(repo/'scripts'))
 import stageao_readonly_decoder as d
 import stageao_package as pk
 fw=p.read_bytes()
 old=d.FW_VERSION
 try:
  d.FW_VERSION='FM-1_794';_,_,rows=d.parse_ufw(fw)
 finally:d.FW_VERSION=old
 area=d.decrypt_app_area(rows[0]['raw'])
 app=d.jlfs_entry(area,0x4020);top=d.jlfs_entry(area,0x4000);cfg=d.jlfs_entry(area,0x4040)
 ensure(pk.crc(area[0x4120:0x4120+app['length']])==app['data_crc'],'app CRC')
 ensure(pk.crc(area[0x4020:0x4000+top['length']])==top['data_crc'],'app_area CRC')
 ensure(top['length']+0x4000<=0x80000-16384,'app / cfg reserve')
 ensure(0x4000+cfg['offset']+cfg['length']<=0x80000-16384,'cfg / sample overlap')
 head=area[0x80000:0x80400];A=area[0x80400:0x93000]
 ensure(len(A)==SIZE and sha(A)==PIN_A,'original Sample A hash')
 ensure(head[:4]==b'BMA1' and int.from_bytes(head[4:8],'little')==1,'slot header')
 ensure(int.from_bytes(head[8:12],'little')==SIZE,'header length')
 ensure(int.from_bytes(head[12:16],'little')==zlib.crc32(A),'A CRC32')
 ensure(int.from_bytes(head[16:20],'little')==14400,'header sample rate')
 appblob=area[0x4120:0x4120+app['length']]
 # Restored B/C offsets are from the independent Stage AO FIX2 audit.
 B=appblob[0x176b6:0x176b6+SIZE];C=appblob[0x2a2b6:0x2a2b6+SIZE]
 ensure(sha(B)==PIN_B and sha(C)==PIN_C,'corrected B/C byte integrity')
 return p,head+A,A,{'A':sha(A),'B':sha(B),'C':sha(C)}

def check_local_source(repo):
 for name,pin in [(repo/'companion/bboy_assetproto.py',PIN_PROTOCOL),
                  (repo/'hardware/ac791n/project/bba_slot.c',PIN_SLOT),
                  (repo/'hardware/ac791n/project/bba_bbx1.c',PIN_BBX)]:
  ensure(name.is_file(),str(name)+' absent — Stage AM / AD files required')
  ensure(sha(name.read_bytes())==pin,'source changed from tested revision: '+str(name))
 # Do not treat this as authorization to flash. Capture proof of missing linkage.
 src=repo/'hardware/ac791n/build/stageao_link/bboy_beta43.c'
 ensure(src.is_file(),'Stage AO linked source missing')
 s=src.read_text()
 ensure('stageao_validate_boot()' in s and 'bba_a_valid' in s, 'Stage AO boot gate not present')
 ensure('stagean_bbu_disabled.c' in s, 'inherited journal write-lock missing')
 ensure('stagean_usb_receipt.c' in s and 'stagean_bba_readonly.c' in s, 'read-only BBX1 bridge changed')
 return s

def build_bridge(repo,out):
 src=Path(__file__).resolve().parents[1]/'tests/stageAP/stageap_bridge.c'
 prj=repo/'hardware/ac791n/project';lib=out/('libstageap_host.dylib' if sys.platform=='darwin' else 'libstageap_host.so')
 compiler=os.environ.get('CC','cc')
 cmd=[compiler,'-std=c11','-O2','-Wall','-Wextra','-Werror',*(['-dynamiclib'] if sys.platform=='darwin' else ['-shared','-fPIC']),
      '-I',str(prj),str(src),str(prj/'bba_slot.c'),str(prj/'bba_bbx1.c'),'-o',str(lib)]
 subprocess.run(cmd,check=True)
 c=ctypes.CDLL(str(lib));c.ap_reset.argtypes=[];c.ap_reset.restype=None
 c.ap_approve.argtypes=[ctypes.c_int];c.ap_load_seed.argtypes=[ctypes.c_void_p,ctypes.c_uint];c.ap_load_seed.restype=ctypes.c_int
 c.ap_send.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_uint,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.POINTER(ctypes.c_uint)]
 c.ap_send.restype=ctypes.c_int;c.ap_valid.restype=ctypes.c_int;c.ap_playable.restype=ctypes.c_int
 c.ap_erase_count.restype=ctypes.c_uint;c.ap_program_count.restype=ctypes.c_uint
 c.ap_slot_read.argtypes=[ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint];c.ap_slot_read.restype=ctypes.c_int
 c.ap_bitflip.argtypes=[ctypes.c_uint];c.ap_fail_program.argtypes=[ctypes.c_int]
 return c

def cbytes(data):return (ctypes.c_uint8*len(data)).from_buffer_copy(data)
def run(repo,out):
 os.chdir(repo)
 check_local_source(repo)
 fw,seed,audio,hashes=checked_package(repo)
 sys.path.insert(0,str(repo/'companion'))
 import bboy_assetproto as proto
 ensure(sha(Path(proto.__file__).read_bytes())==PIN_PROTOCOL,'Companion protocol mismatch')
 c=build_bridge(repo,out);c.ap_reset();status=ctypes.c_uint()
 def send(packet,t=1,idle=1,blank=1,backup=1):
  got=c.ap_send(cbytes(packet),len(packet),t,idle,blank,backup,ctypes.byref(status))
  ensure(got==1,'BBX1 wire was not recognised')
  return status.value
 def load():
  c.ap_reset();c.ap_approve(1);ensure(c.ap_load_seed(cbytes(seed),len(seed))==0,'host seed load')
  ensure(c.ap_valid()==0 and c.ap_playable()==1,'old Sample A seed did not validate')
 checks=[]
 def check(label,ok):ensure(ok,label);checks.append(label)
 nonce=1234;hdr=proto.make_packet(proto.OP_BEGIN,nonce,'A',0,proto.begin_header(audio))
 c.ap_reset();s=send(hdr);check('Writer LOCKED by default',s==3 and c.ap_erase_count()==0)
 c.ap_approve(1);s=send(hdr,backup=0);check('Missing backup rejects destructive erase',s==3 and c.ap_erase_count()==0)
 s=send(hdr,idle=0);check('Transport busy rejects destructive erase',s==4 and c.ap_erase_count()==0)
 s=send(hdr,blank=0);check('Nonblank project rejects destructive erase',s==3 and c.ap_erase_count()==0)
 load()
 plan=proto.plan_slot('A',audio,nonce)
 s=send(plan['begin_packet']);check('BEGIN accepted; exactly 19 sectors erased',s==1 and c.ap_erase_count()==19)
 check('Simulated playback eligibility invalidated at BEGIN',c.ap_playable()==0 and c.ap_valid()!=0)
 s=send(plan['packets'][1],2);check('Out-of-order DATA refused',s==7)
 s=send(proto.make_packet(proto.OP_DATA,nonce+1,'A',0,audio[:32]),2);check('Wrong session nonce refused',s==6)
 for i,p in enumerate(plan['packets']):
  s=send(p,i+2)
  if s!=1:raise AssertionError(f'STOP: DATA packet {i}: status {s}')
 check('All 2400 real Companion DATA packets accepted',len(plan['packets'])==2400 and c.ap_program_count()==300)
 s=send(plan['verify_packet'],2403);check('Companion VERIFY CRC accepted',s==2)
 check('VERIFY alone cannot activate audio',c.ap_playable()==0 and c.ap_valid()!=0)
 s=send(plan['activate_packet'],2404);check('ACTIVATE commits final header and CRC',s==2 and c.ap_valid()==0 and c.ap_playable()==1)
 buf=(ctypes.c_uint8*len(seed))()
 ensure(c.ap_slot_read(0,buf,len(seed))==0,'NOR readback')
 check('Slot bytes equal original packaged audio image',bytes(buf)==seed)
 c.ap_bitflip(1024+123);check('Corrupt stored audio rejected by CRC',c.ap_valid()==-4)
 load();send(plan['begin_packet']);
 c.ap_fail_program(302)
 for i,p in enumerate(plan['packets']):
  st=send(p,i+2)
  if st!=1:raise AssertionError(f'STOP: final-commit test data packet {i}, status {st}')
 ensure(send(plan['verify_packet'],2403)==2,'pre-commit VERIFY in commit-failure test')
 st=send(plan['activate_packet'],2404)
 check('Failed final commit marker cannot activate audio',st==8 and c.ap_valid()!=0 and c.ap_playable()==0)
 load();s=send(plan['begin_packet']);send(plan['packets'][0],2)
 s=send(plan['abort_packet'],3);check('ABORT leaves incomplete audio uncommitted',s==1 and c.ap_valid()!=0 and c.ap_playable()==0)
 load();send(plan['begin_packet']);
 c.ap_fail_program(2)
 fail_status=None
 for i,p in enumerate(plan['packets'][:16]):
  fail_status=send(p,i+2)
  if fail_status!=1:break
 check('Failed page program cannot commit',fail_status==5 and c.ap_valid()!=0)
 load();send(plan['begin_packet'])
 s=send(plan['packets'][0],2);s=send(plan['packets'][1],8000)
 check('Expired BBX1 session is rejected',s==6 and c.ap_valid()!=0)
 outreport={'stage':'AP','result':'PASS' if len(checks)==18 else 'INCOMPLETE',
 'tests_passed':len(checks),'tests':checks,
 'firmware':str(fw),'firmware_sha256':sha(fw.read_bytes()),'sample_sha256':hashes,
 'sample_a_bytes':SIZE,'data_packets':2400,'program_pages':300,'erased_sectors':19,
 'review_only':True,'hardware_writes':False,'limitations':[
 'The C bridge models NOR memory in host RAM; it does not access or emulate AC791N SFC hardware.',
 'Playback-validity invalidation on BEGIN is enforced ONLY in the host bridge; it is not yet wired in the FM-1_794 firmware.',
 'Original FM-1_794 BBX1 receiver remains read-only; successful test does not imply physical sample-swapping ability.',
 'Companion receipt flow does not yet send ACTIVATE to a writable device.',
 'FM-1_794 project journal writes are disabled, so previous project-persistence behaviour must be addressed separately.',
 'No hardware flashing approval is granted.'
 ]}
 (out/'StageAP_Integration_Report.json').write_text(json.dumps(outreport,indent=2)+'\n')
 lines=['STAGE AP — EXISTING COMPANION BBX1 → STAGE AM STORAGE → STAGE AO PACKAGE',
        f'RESULT: {len(checks)} INTEGRATION CHECKS PASS',
        f'Authenticated corrected review image: {sha(fw.read_bytes())}',
        'All 3 original sounds preserved; real Companion A packets drive real C code in host NOR.',
        'STOP FOR HARDWARE: firmware USB/SFC write bridge and playback gate still NOT connected.','']
 lines.extend('PASS — '+c for c in checks)
 lines+=['','NO DEVICE ACCESS. NO FIRMWARE INSTALLATION. NO FLASH APPROVAL.']
 (out/'StageAP_Integration_Report.txt').write_text('\n'.join(lines)+'\n')
 print('\n'.join(lines))

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path('.'))
 p.add_argument('--out',type=Path,default=Path('hardware/ac791n/build/stageap_host'))
 a=p.parse_args();repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 try:run(repo,out)
 except Exception as exc:
  (out/'StageAP_Integration_Report.txt').write_text('STAGE AP: STOP / INCOMPLETE\n'+str(exc)+'\nNO HARDWARE FLASHING APPROVAL.\n')
  raise
if __name__=='__main__':main()
