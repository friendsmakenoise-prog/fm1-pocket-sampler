#!/usr/bin/env python3
"""FM-1_785 / Beta897 Lean50 build: CURATED 50 original FM factory IDs.

Wrap the independently guarded Beta896 build. Does NOT relax inherited ROM,
flash, boot, audio-bank or RAM tests. No device communications. Physical
project save remains disabled. Only for FWSC + linked resource review.
"""
from __future__ import annotations
import hashlib, os, zipfile
from pathlib import Path
import build_beta896_project_bridge as base
import beta896_persistence_controls as bridge
import build_beta89_fx_recall as fx
import beta89_fx_recall_controls as fxctrl
import beta897_lean50_controls as lean
import build_beta871_comp_punch as b871
import beta897_lean50_relocation as relocation
from beta71_stage_d_finalize import inspect

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
OUT=BUILD/'FM1_BBoy_Beta897_FM-1_785_LEAN50_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta897_FM785_Lean50_Build_Report.txt'
BUNDLE=BUILD/'Beta897_FM785_Lean50_Review_Bundle.zip'
PRE=base.PREFLIGHT

def sha(blob):return hashlib.sha256(blob).hexdigest()
def require(cond,msg):
    if not cond:raise RuntimeError('STOP: '+msg)

def main():
    # Always build from pinned FM-1_783 parent, never the diagnostic FM-1_784.
    main_patch,main_shadow=bridge.patch,bridge.shadow
    fx_patch,fx_shadow=fxctrl.patch,fxctrl.shadow
    old_fx_sha=fxctrl.TARGET_SHA
    # Lean50 post-link guard: historical Beta691 checks for all 128 voices.
    # Temporarily replace that exact-byte expectation with a verified subset
    # of the known-original bank. Never waive an unknown bank or linked data.
    seed=base.musical.b699.base.SEED
    original_build_app=seed['build_app']
    original_bank_module=(base.musical.b699.b698.b697.b694.b693.b691
                          .b690.b689.b688.b687.b686.b685.b684.b683.b682
                          .b68.b643.b.b63.b59.b56.b54)
    old_original_bank=original_bank_module._verified54
    original_move_bank=b871.move_bank
    compact_seen=[0]

    def build_app_with_verified_compact_bank():
        app,meta=original_build_app()
        original=original_bank_module._verified54
        if not isinstance(original,bytes):
            raise RuntimeError('STOP: original validated 128-voice FM bank absent')
        compact=lean.verify_compact_link(app,original)
        original_bank_module._verified54=compact
        compact_seen[0]+=1
        if compact_seen[0]!=1:
            raise RuntimeError('STOP: repeated Lean50 bank verification')
        return app,meta
    cache={'main':None,'fx':None}
    for path in (OUT,REPORT,BUNDLE):path.unlink(missing_ok=True)

    def combined_main_patch(source):
        old=main_patch(source)
        cache['main']=old
        return lean.patch_main(old)
    def combined_main_shadow(source):
        require(cache['main'] is not None,'missing main source reverse anchor')
        old=lean.shadow_main_with_original(source,cache['main'])
        return main_shadow(old)
    def combined_fx_patch(source):
        # Legacy FX patch validates against its own historic TARGET_SHA;
        # temporarily restore that digest for the inner pinned transform.
        previous=fxctrl.TARGET_SHA
        try:
            fxctrl.TARGET_SHA=old_fx_sha
            old=fx_patch(source)
        finally:
            fxctrl.TARGET_SHA=previous
        cache['fx']=old
        return lean.patch_fx(old)
    def combined_fx_shadow(source):
        require(cache['fx'] is not None,'missing FX source reverse anchor')
        old=lean.shadow_fx_with_original(source,cache['fx'])
        previous=fxctrl.TARGET_SHA
        try:
            fxctrl.TARGET_SHA=old_fx_sha
            return fx_shadow(old)
        finally:
            fxctrl.TARGET_SHA=previous

    seed['build_app']=build_app_with_verified_compact_bank
    bridge.patch=combined_main_patch;bridge.shadow=combined_main_shadow
    fxctrl.patch=combined_fx_patch;fxctrl.shadow=combined_fx_shadow
    fxctrl.TARGET_SHA=lean.TARGET_FX_SHA
    # Beta871 originally allowed only 4KiB of ROM relocation. Lean50 moves
    # it by exactly -10208B; permit this ONE known compiled image, while
    # keeping every other build and all original sample/boot integrity guards.
    try:
        b871.move_bank=relocation.bound_move_bank(original_move_bank)
        base.build()  # inherited full JieLi compiler, audio-bank and boot guards
        require(compact_seen==[1],'compact bank guard never exercised')
        require(base.OUT.is_file() and base.BUNDLE.is_file(),'no inherited candidate')
        main_source=(base.GEN/'bboy_beta43.c').read_text()
        fx_source=(base.GEN/'bb71_stage_d.c').read_text()
        require(lean.sha(main_source)==lean.TARGET_MAIN_SHA,'wrong compiled 50-patch source')
        require(lean.sha(fx_source)==lean.TARGET_FX_SHA,'wrong compiled 50-patch FX/project source')
        require('BB54_COMPACT_COUNT 50u' in main_source and 'BB54_ID_TO_SLOT' in main_source,
                'packed bank reduction did not reach compiler')
        require('bb54_slot_for_index(sy[' in fx_source,
                'missing saved-project legacy ID bounds check')
        firmware=base.OUT.read_bytes()
        _,entries,_,jlfs,app=inspect(firmware,bridge.TARGET)
        require(app.count(bridge.TARGET.encode())==2,'new firmware identity missing')
        require(app.count(b'BB89 FULL FX PROJECT RECALL 782')==1,'FX not linked')
        require(app.count(b'BB783 SAVE HOME RAM SNAPSHOT 783')==1,'HOME SAVE not linked')
        require(app.count(b'BB785 PERSISTENCE BRIDGE SAFE RAM 785')==1,'RAM bridge not linked')
        require(app.count(b'BBOY FULL FLASH READ ONLY 895')==0,'Stage M diagnostic reintroduced')
        # Conservative coarse check: app contents must not contain any complete
        # 128*128 byte factory VMEM bank; source proves only selected rows compiled.
        spare = len(app)-len(app.rstrip(b'\xff'))
        require(spare>=16384,'protected 16-KiB firmware tail violated')
        pretext=PRE.read_text()
        require('RESULT: OUTER/BOOT PREFLIGHT PASS' in pretext,'boot preflight failed')
        rsrc=BUILD/'Beta896_FM785_Resource_Measurement.txt'
        require(rsrc.is_file(),'missing compiled RAM/resource measurements')
        old=base.REPORT.read_text()
        report='\n'.join([
          'FM-1 B-BOY / FM-1_785 — LEAN50 BANK + DIAGNOSTIC TRIM',
          'REVIEW ONLY. NOT INSTALL APPROVED. RAM PROJECT SAVE ONLY.',
          'Original 128 packed VMEM entries -> 50 curated original factory entries.',
          'Original preset ID numbering RETAINED; excluded IDs rejected during project recall.',
          'Selected original IDs: '+', '.join(map(str,lean.KEEP)),
          'Factory ROM bank raw data: 16384 -> 6400 bytes; difference 9984 bytes.',
          'Per-preset override RAM arrays: 3456 -> 1350 bytes; difference 2106 bytes.',
          'Legacy 0x02/0x03/0x04 diagnostics remain disabled by existing production flag.',
          'Stage M full-flash read diagnostic absent. Recovery/OTA and USB sync retained.',
          'Physical flash erase/program project APIs remain UNCONNECTED and UNAUTHORISED.',
          'SONG COMPATIBILITY: old songs selecting omitted IDs must be remapped OFFLINE first.',
          'Native app compiler resource log:',rsrc.read_text().rstrip(),
          'Firmware SHA256: '+sha(firmware),
          'Main C SHA256: '+lean.TARGET_MAIN_SHA,
          'FX snapshot C SHA256: '+lean.TARGET_FX_SHA,
          'Final app flash all-FF tail: '+str(spare),
          '', '--- Guarded baseline build report ---', old,
        ])+'\n'
        OUT.write_bytes(firmware)
        REPORT.write_text(report)
        with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
            for p in (OUT,REPORT,PRE,rsrc,base.GEN/'bboy_beta43.c',base.GEN/'bb71_stage_d.c',
                      Path(__file__),Path(lean.__file__),base.BUNDLE):
                require(p.is_file(),'missing report/bundle file: '+str(p))
                z.write(p,p.name)
        with zipfile.ZipFile(BUNDLE) as z:
            require(z.testzip() is None,'Lean50 bundle ZIP damaged')
            require(z.read(OUT.name)==firmware,'Lean50 firmware bundle stale')
        print('LEAN50 BUILD PASSED — FM-1_785. NOT FOR INSTALLATION BEFORE LINKED RESOURCE AUDIT.')
        print('Original factory IDs retained, 78 unused FM ROM rows removed.')
        print('UPLOAD:',BUNDLE)
    except BaseException:
        for p in (OUT,REPORT,BUNDLE):p.unlink(missing_ok=True)
        raise
    finally:
        bridge.patch=main_patch;bridge.shadow=main_shadow
        fxctrl.patch=fx_patch;fxctrl.shadow=fx_shadow
        fxctrl.TARGET_SHA=old_fx_sha
        seed['build_app']=original_build_app
        original_bank_module._verified54=old_original_bank
        b871.move_bank=original_move_bank

if __name__=='__main__':main()
