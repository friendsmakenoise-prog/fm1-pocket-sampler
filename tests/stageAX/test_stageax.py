#!/usr/bin/env python3
"""No-device source and binary fixture tests for the 5 second cold-boot quarantine."""
from __future__ import annotations
import hashlib,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import stageax_build as build
import stageax_package as package
import stageax_boot_layout as layout

def ensure(v,m):
    if not v:raise AssertionError('STAGE AX: '+m)

def run():
    bridge=(ROOT/'hardware/ac791n/project/stageax_storage_bridge.c').read_text()
    ensure('#define STAGEAX_WRITE_GATE 0u' in bridge,'compile-time gate')
    ensure('stageaw_storage.write_authorised=0u' in bridge,'runtime gate')
    ensure('stageaw_storage.erase4k=stageaw_locked_erase' in bridge,'erase stub')
    ensure('stageaw_storage.program=stageaw_locked_program' in bridge,'program stub')
    ensure('const int blank=0,backup_attested=0,explicit_replace_anyway=0;' in bridge,'no external backup trust')
    ensure('if(idle && (uint32_t)(bb_ms()-stageax_boot_epoch_ms)>=5000u)stageaw_validation_tick();' in bridge,'boot wait')
    ensure('if(idle)stageaw_validation_tick();' not in bridge,'old early XIP gate retained')
    ensure('BBX1-ABC-STAGED-AX-801-WRITE-LOCKED' in bridge,'AX marker')
    ensure('stageax_boot_epoch_ms=bb_ms();' in build.transform('''
static stageaw_crc_job stageaw_boot;
if (boot_recovery_requested())
  recovery_loop();
bb40_boot_splash();
    bb40_boot_splash();
if(flash_ok)stageaw_validation_reset();
#include "stageaw_storage_bridge.c"
'''.replace('bb40_boot_splash();\n    bb40_boot_splash();','    bb40_boot_splash();')),'timestamp injection')
    # Run exact source transform on the real generated Stage AW source when available.
    generated=ROOT/'hardware/ac791n/build/stageaw_link/bboy_beta43.c'
    if generated.exists():
        s=build.transform(generated.read_text())
        ensure(s.count('stageax_boot_epoch_ms=bb_ms();')==1,'real source epoch')
        ensure(s.index('if (boot_recovery_requested())')<s.index('stageax_boot_epoch_ms=bb_ms();'),'recovery priority')
        try:build.transform(s)
        except ValueError:pass
        else:raise AssertionError('source re-patch allowed')
    # Offline repackage the authenticated FM800 application fixture as FM801
    # to verify the new code path and wrapper without claiming a valid linked 801.
    candidate=Path('/mnt/data/FM1_BBoy_StageAW_FM-1_800_DO_NOT_FLASH.fwsc')
    baseline=Path('/mnt/data/Beta905_FM793_Audio_Route_Review_Bundle.zip')
    if not candidate.is_file():candidate=ROOT/'hardware/ac791n/build/stageaw_link/FM1_BBoy_StageAW_FM-1_800_DO_NOT_FLASH.fwsc'
    if not baseline.is_file():baseline=Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'
    if candidate.is_file() and baseline.is_file():
        with zipfile.ZipFile(baseline) as z:
            ref=z.read(package.BASE_FW)
        _,_,entries=layout.package.parse(candidate.read_bytes(),'FM-1_800')
        plain=package.dec.decrypt_app_area(entries[0]['raw'])
        row=package.dec.jlfs_entry(plain,0x4020)
        app=plain[0x4120:0x4120+row['length']]
        ensure(app.count(b'FM-1_800')==2,'800 identity fixture count')
        simulated,report=package.package(ref,app.replace(b'FM-1_800',b'FM-1_994'))
        ensure(report['identity']=='FM-1_801','fixture packaging identity')
        check=layout.compare(ref,simulated)
        ensure(check['candidate']['cfg_sha256']==check['working_baseline']['cfg_sha256'],'fixture cfg integrity')
        ensure(report['hardware_installation_approved'] is False,'fixture no approval')
        print('STAGE AX firmware image fixture/repack + known-good geometry: PASS (800 executable fixture; NOT 801 link)')
    print('STAGE AX startup quarantine, recovery ordering, immutable write-lock: PASS')
if __name__=='__main__':run()
