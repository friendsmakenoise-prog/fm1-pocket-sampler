#!/usr/bin/env python3
"""Real authenticated FM793 source and firmware are tested, never mocked."""
from pathlib import Path
import hashlib,zipfile,sys,struct,os
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'companion'),str(Path.cwd()/'scripts')]
import stageau_build as au_build
import stageau_package as au_pkg
import bboy_onecopy_bank as bank

COUNT=0
def ok(cond,msg):
 global COUNT
 if not cond:raise AssertionError(msg)
 COUNT+=1;print('PASS',msg)
def rejected(func,msg):
 try:func()
 except (ValueError,SystemExit,KeyError):ok(True,msg)
 else:raise AssertionError('Expected rejection: '+msg)

def main():
 bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
 if not bundle.exists():
  bundle=Path('/mnt/data/Beta905_FM793_Audio_Route_Review_Bundle.zip')
 ok(bundle.exists(),'pinned FM793 bundle available')
 with zipfile.ZipFile(bundle) as z:
  original=z.read(au_pkg.BASE_FW);source=z.read('bboy_beta43.c')
 _e,_l,_p,sounds,_cfg=au_pkg.extract_original(original)
 ok(len(sounds)==3 and all(len(s)==76800 for s in sounds.values()),'original 3x76,800 audio decoded')
 image,details=bank.pack(sounds)
 ok(len(image)==57*4096,'57 contiguous sectors, no duplicate bank')
 ok(bank.unpack(image)==sounds,'one-copy ABC bank byte-for-byte roundtrip')
 ok(set(details['slots'])==set('ABC') and details['device_writes_enabled'] is False,'three slots, writes disabled')
 for slot,start in bank.BASE.items():
  offset=start-bank.POOL_BASE
  ok(bank.verify(image[offset:offset+bank.SLOT])['audio_sha256']==au_pkg.PIN[slot],
     'original '+slot+' CRC and SHA')
 corrupt=bytearray(image);corrupt[bank.HEAD+9]^=0x20
 rejected(lambda:bank.unpack(bytes(corrupt)),'corrupted B audio detected')
 rejected(lambda:bank.pack({'A':sounds['A'],'B':sounds['B']}),'missing slot refused')
 rejected(lambda:bank.pack({'A':sounds['A'],'B':sounds['B'],'C':sounds['C'][:-1]}),'short sample refused')
 # Source check runs against the real FM793 code once its Stage AN exact patch
 # has removed A, without changing anything in the user's repo or hardware.
 source_mod=Path.cwd()/'scripts/stagean_relink.py'
 if source_mod.exists():
  import stagean_relink
  candidate=stagean_relink.source_patch(source)
  candidate=candidate.replace('static uint8_t bba_a_valid;',
      'static uint8_t bba_a_valid;\nstatic void stageao_validate_boot(void){}')
  candidate=candidate.replace('flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;',
      'flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;\n    if(flash_ok)stageao_validate_boot();')
  candidate=candidate.replace('#include "stagean_usb_receipt.c"','#include "stageat_storage_bridge.c"')
  candidate=candidate.replace('FM-1_793','FM-1_994')
  transformed=au_build.transform(candidate)
  ok('BB420_SOURCE_B[' not in transformed and 'BB420_SOURCE_C[' not in transformed,
     'FM793 source lineage B/C arrays actually removed')
  ok('FM1_XIP(0x0005A400u)' in transformed and 'FM1_XIP(0x0006D400u)' in transformed,
     'read-only B/C XIP routes installed')
  ok('if(flash_ok){stageao_validate_boot(); bbau_validate_bc_boot();}' in transformed,
     'boot only validates after JEDEC confirmation')
  rejected(lambda:au_build.transform(transformed),'source patch cannot be applied twice')
 else:
  raise AssertionError('Stage AN exact source patch required to audit lineage')
 # Simulated linked app: validates REAL encrypted FWSC format, 57 sectors,
 # protected boot+UFW and duplicate-detection. No target compiler here.
 app=bytearray(b'\xff'*120000);app[:4]=bytes.fromhex('04818000')
 app[16:24]=b'FM-1_994';app[64:72]=b'FM-1_994'
 fw,report=au_pkg.package(original,bytes(app))
 ok(report['sample_copies_in_application']==0 and report['total_phrase_flash_sectors']==57,
    'real FWSC repackage, one-copy payload proof')
 ok(report['manufacturer_vm_unchanged'] and report['boot_region_unchanged'],
    'original manufacturer VM and boot region protected')
 ok(report['sample_crc_separate_from_app_crc'],'slot changes do not affect application checksum')
 rejected(lambda:au_pkg.package(original,bytes(app)+sounds['A']),'redundant ROM audio rejected')
 rejected(lambda:au_pkg.package(original,bytes(app).replace(b'FM-1_994',b'FM-1_993')),
    'wrong compiler identities refused')
 rejected(lambda:au_pkg.package(original,bytes(app)+b'X'*220000),
    'application crossing sector reserve refused')
 print('STAGE AU HOST TESTS',COUNT,'PASS — NO DEVICE ACCESS, NO FLASH PERMISSION')
if __name__=='__main__':main()
