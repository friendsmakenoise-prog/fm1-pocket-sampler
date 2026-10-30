#!/usr/bin/env python3
"""Read-only regression. Requires Stage AV generated source on the Mac for full check;
the isolated source and firmware packaging checks also run on the test fixture."""
from __future__ import annotations
import hashlib,sys,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'scripts'))
import stageav_build as av
import stageaw_build as aw
import stageaw_package as package

def check(ok,msg):
 if not ok:raise AssertionError('Stage AW '+msg)

def run():
 bridge=(R/'hardware/ac791n/project/stageaw_storage_bridge.c').read_text()
 check('#define STAGEAW_WRITE_GATE 0u' in bridge,'hard gate')
 check('stageaw_storage.write_authorised=0u' in bridge,'permission gate')
 check('stageaw_storage.erase4k=stageaw_locked_erase' in bridge,'physical erase block')
 check('stageaw_storage.program=stageaw_locked_program' in bridge,'physical program block')
 check('const int blank=0,backup_attested=0,explicit_replace_anyway=0;' in bridge,'backup/blank authority')
 check('stageaw_progress_request(p,n,&a)' in bridge,'read-only progress reply')
 check('stageaw_validation_tick();' in bridge,'foreground hook')
 check('STAGEAW_WRITE_GATE 1u' not in bridge,'write permission still blocked')
 check('stageav_storage' not in bridge,'legacy A-only storage remains')
 test='prefix'+av.BOOT+'\nif(flash_ok)stageav_validate_boot();\n#include "stageav_storage_bridge.c"\nend'
 patched=aw.transform(test)
 check(patched.count('#include "stageaw_storage_bridge.c"')==1,'swap bridge replacement')
 check('stageav_validate_boot' not in patched,'monolithic CRC survived')
 check(patched.count('stageaw_validation_reset();')==1,'startup reset')
 try:aw.transform(patched)
 except ValueError:pass
 else:raise AssertionError('repeat source patch accepted')
 stageav=R/'hardware/ac791n/build/stageav_link/bboy_beta43.c'
 if stageav.is_file():
  source=stageav.read_text()
  check(aw.transform(source).count('stageaw_validation_reset();')==1,
        'real AV generated source patch')
 # Always independently parse the already uploaded and authenticated AV image
 # using the same physically mapped one-copy audio checks.
 fw_path=R/'hardware/ac791n/build/stageav_link/FM1_BBoy_StageAV_FM-1_799_DO_NOT_FLASH.fwsc'
 if not fw_path.exists():
  fw_path=R/'tests/stageAW/fixtures/FM1_BBoy_StageAV_FM-1_799_DO_NOT_FLASH.fwsc'
 if fw_path.exists():
  fw=fw_path.read_bytes()
  check(hashlib.sha256(fw).hexdigest()==
    'd9cf535fc401f1f29c088fa7e777c77e082e3aaeb039a23af7a0f1d90baf35da',
    'FM799 firmware SHA')
  _,_,entries=package.parse(fw,'FM-1_799')
  dec=package.dec.decrypt_app_area(entries[0]['raw'])
  appmeta=package.dec.jlfs_entry(dec,0x4020)
  app=dec[0x4120:0x4120+appmeta['length']]
  check(hashlib.sha256(app).hexdigest()!=hashlib.sha256(bytes(len(app))).hexdigest(),
       'nonempty application')
  check(app.count(b'FM-1_799')==2,'source two identity markers')
  # Repackage the exactly authentic AV app with new ID to verify the NEW
  # packager/format without pretending this is the new linked application.
  bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
  if not bundle.is_file():bundle=R/'tests/stageAW/fixtures/Beta905_FM793_Audio_Route_Review_Bundle.zip'
  if bundle.is_file():
   with zipfile.ZipFile(bundle) as z:
    reference=z.read(package.BASE_FW)
   simulated,report=package.package(reference,app.replace(b'FM-1_799',b'FM-1_994'))
   check(report['sample_copies_in_application']==0,'no embedded audio copies')
   check(report['sample_crc_separate_from_app_crc'],'audio CRC separation')
   check(report['identity']=='FM-1_800','new identity')
   check(len(simulated)==len(fw),'review wrapper extent unchanged')
   print('Stage AW offline package regression: PASS (AV executable fixture only; not AW link)')
 print('Stage AW source/safety regression: PASS; no device access, no flash approval')
if __name__=='__main__':run()
