#!/usr/bin/env python3
"""Stage AV fail-closed source migration + authenticated one-copy packaging checks."""
import hashlib,json,sys,zipfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'scripts'))
import stageav_build as build
import stageav_package as pkg

def require(b,m):
 if not b:raise RuntimeError('STOP Stage AV test: '+m)

def main():
 parent=R/'hardware/ac791n/build/stageau_link'
 report=json.loads((parent/'StageAU_Link_Report.json').read_text())
 require(report['result']=='LINK SUCCESS — REVIEW ONLY','Stage AU link missing')
 require(report['app_sha256']==build.PARENT_APP_SHA,'unpinned parent link')
 old=(parent/'bboy_beta43.c').read_text()
 new=build.transform(old)
 require(new.count('#include "stageav_storage_bridge.c"')==1,'missing shared bridge')
 require('stageao_validate_boot' not in new and 'bbau_validate_bc_boot' not in new,
         'duplicate CRC validators remain')
 require(new.count('stageav_validate_boot();')==1,'boot validator call count')
 require(new.count('BB420_SOURCE_B[')==0 and new.count('BB420_SOURCE_C[')==0,
         'B/C arrays have reappeared')
 try:build.transform(new)
 except ValueError:pass
 else:raise RuntimeError('a repeat patch was accepted')
 try:build.transform(old.replace('#include "stageau_storage_bridge.c"',
                                 '#include "bba_bbx1.c"'))
 except ValueError:pass
 else:raise RuntimeError('an unexpected source parent was accepted')
 bridge=(R/'hardware/ac791n/project/stageav_storage_bridge.c').read_text()
 require('#define STAGEAV_WRITE_GATE 0u' in bridge and
         'stageav_storage.write_authorised=0u' in bridge and
         'stageav_locked_erase' in bridge and
         'stageav_locked_program' in bridge,'compiled safety gate missing')
 require('stageav_storage.erase4k=stageav_locked_erase' in bridge and
         'stageav_storage.program=stageav_locked_program' in bridge,
         'platform NOR callbacks can be destructive')
 require('bba_bbx1_receive(' not in bridge and
         'bbav_bbx1_receive(' in bridge,'old A-only receiver still used')
 require('0x16u' in bridge and '0x17u' in bridge,'read-only status lost')
 image=parent/'FM1_BBoy_StageAU_FM-1_798_DO_NOT_FLASH.fwsc'
 bundle=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
 require(image.is_file() and bundle.is_file(),'Stage AU image or pinned FM793 bundle missing')
 with zipfile.ZipFile(bundle) as z:ref=z.read(pkg.BASE_FW)
 _,_,entries=pkg.parse(image.read_bytes(),'FM-1_798')
 flash=pkg.dec.decrypt_app_area(entries[0]['raw'])
 meta=pkg.dec.jlfs_entry(flash,0x4020)
 app=flash[0x4120:0x4120+meta['length']]
 require(app.count(b'FM-1_798')==2,'Stage AU compiled identities missing')
 parent_app=app.replace(b'FM-1_798',b'FM-1_994')
 _,repack=pkg.package(ref,parent_app)
 require(repack['result']=='PASS — REVIEW IMAGE ONLY: NEVER FLASH' and
         repack['sample_copies_in_application']==0 and
         repack['boot_region_unchanged'],'one-copy package regression')
 print('STAGE AV: guarded source transform, boot CRC unification, read-only bridge and authenticated image packaging PASS')

if __name__=='__main__':main()
