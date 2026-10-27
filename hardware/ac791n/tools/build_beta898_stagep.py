#!/usr/bin/env python3
"""FM-1_786 / Stage P - full linked project journal, firmware REVIEW ONLY.

Inherits exact verified FM-1_785 Lean50 source, samples and compiler chain.
New project journal is *compiled* and linked, physical NOR backend unassigned.
No USB/device I/O, install or flash operations in this builder.
"""
from __future__ import annotations
import hashlib,zipfile,subprocess,sys
from pathlib import Path
import build_beta897_lean50 as legacy
import beta897_lean50_controls as lean
import beta897_lean50_relocation as reloc
import build_beta896_project_bridge as old_core
import beta896_persistence_controls as original_bridge
import build_beta898_stagep_core as core
import beta898_stagep_controls as stagep
import beta898_stagep_carry as carry
from beta71_stage_d_finalize import inspect

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'; GEN=old_core.GEN
OUT=BUILD/'FM1_BBoy_Beta898_FM-1_786_JOURNAL_LINK_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta898_FM786_Journal_Link_Build_Report.txt'
PREFLIGHT=BUILD/'Beta898_FM786_Journal_Link_Preflight.txt'
BUNDLE=BUILD/'Beta898_FM786_Journal_Link_Review_Bundle.zip'
RESOURCE=BUILD/'Beta896_FM785_Resource_Measurement.txt'
PINNED_785_SHA='52e47ba37342687087be822f2807794412bc3022848a4eb202df4e1fca1588f3'
PARENT_FW=BUILD/'FM1_BBoy_Beta897_FM-1_785_LEAN50_REVIEW_ONLY.fwsc'
PATCH_ROOT=ROOT/'hardware/ac791n/project'
CORE_REPORT=BUILD/'Beta898_FM786_Inner_Build_Report.txt'
CORE_OUT=BUILD/'FM1_BBoy_Beta898_Inner_FM-1_786.fwsc'
CORE_ZIP=BUILD/'Beta898_FM786_Inner_Review_Bundle.zip'
LEGACY_OUT=BUILD/'FM1_BBoy_Beta898_Intermediate_FM-1_786.fwsc'
LEGACY_REPORT=BUILD/'Beta898_FM786_Intermediate_Report.txt'
LEGACY_BUNDLE=BUILD/'Beta898_FM786_Intermediate_Review_Bundle.zip'
TARGET_MAIN_SHA=stagep.sha(stagep.patch_main(
    __import__('zlib').decompress((ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib').read_bytes()).decode()))

def need(ok,msg):
    if not ok:raise RuntimeError('STOP: FM-1_786 '+msg)

def build():
    BUILD.mkdir(parents=True,exist_ok=True)
    # Verified installed-FM785 image remains untouched; no new ID reuse.
    need(PARENT_FW.is_file() and hashlib.sha256(PARENT_FW.read_bytes()).hexdigest()==PINNED_785_SHA,
         'installed Lean50 firmware baseline missing or modified')
    for path in (OUT,REPORT,PREFLIGHT,BUNDLE):path.unlink(missing_ok=True)
    previous_patch=lean.patch_main
    previous_shadow=lean.shadow_main_with_original
    previous_sha=lean.TARGET_MAIN_SHA
    previous_reloc=reloc.bound_move_bank
    previous_build=old_core.build
    previous_bridge_target=original_bridge.TARGET
    old_legacy={n:getattr(legacy,n) for n in ('OUT','REPORT','BUNDLE','PRE')}
    old_base={n:getattr(old_core,n) for n in ('OUT','REPORT','PREFLIGHT','BUNDLE')}
    old_core_output={n:getattr(core,n) for n in ('OUT','REPORT','PREFLIGHT','BUNDLE')}

    def linked_patch(source):
        previous=lean.TARGET_MAIN_SHA
        try:
            lean.TARGET_MAIN_SHA=previous_sha
            old=previous_patch(source)
        finally:lean.TARGET_MAIN_SHA=previous
        return stagep.patch_main(old)
    def linked_shadow(current,original):
        previous=lean.TARGET_MAIN_SHA
        try:
            lean.TARGET_MAIN_SHA=previous_sha
            return previous_shadow(stagep.shadow_main(current),original)
        finally:lean.TARGET_MAIN_SHA=previous

    try:
        lean.patch_main=linked_patch
        lean.shadow_main_with_original=linked_shadow
        lean.TARGET_MAIN_SHA=TARGET_MAIN_SHA
        reloc.bound_move_bank=carry.allow_verified_stagep
        original_bridge.TARGET=stagep.PRODUCT
        old_core.build=core.build
        for n,p in (('OUT',LEGACY_OUT),('REPORT',LEGACY_REPORT),('BUNDLE',LEGACY_BUNDLE),('PRE',PREFLIGHT)):
            setattr(legacy,n,p)
        for n,p in (('OUT',CORE_OUT),('REPORT',CORE_REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',CORE_ZIP)):
            setattr(old_core,n,p);setattr(core,n,p)
        # The inner full, original JieLi chain is still responsible for boot,
        # code headroom and original 16KiB reserve, sample data, RAM, FX etc.
        legacy.main()
        need(LEGACY_OUT.is_file() and LEGACY_BUNDLE.is_file(),'linked candidate missing')
        firmware=LEGACY_OUT.read_bytes()
        _,entries,region,jlfs,app=inspect(firmware,stagep.PRODUCT)
        need(app.count(stagep.PRODUCT.encode())==2,'new 786 identity missing or duplicated')
        need(app.count(stagep.NEW_MARKER.encode())==1,'new journal marker missing/duplicated')
        need(app.count(b'BB785 PERSISTENCE BRIDGE SAFE RAM 785')==1,
             'previous HOME SAVE lineage marker removed')
        need(app.count(b'BB89 FULL FX PROJECT RECALL 782')==1 and
             app.count(b'BBOY COMPLETE MUSICAL ARP 721')==1 and
             app.count(b'BB783 SAVE HOME RAM SNAPSHOT 783')==1,
             'musical project/FX/ARP marker missing')
        src=(GEN/'bboy_beta43.c').read_text()
        need(stagep.sha(src)==TARGET_MAIN_SHA and stagep.shadow_main(src) and
             '#include "bbn_journal.c"' in src,'journal not built from pinned 785 source')
        bridge=(GEN/'bbn_persistence_bridge.c').read_text()
        need('BBN_BASE_UNASSIGNED' in bridge and
             'static const bbn_io bb786_io = { 0, BBN_BASE_UNASSIGNED, 0, 0, 0 };' in bridge,
             'unverified on-board NOR region claimed by hardware code')
        for forbidden in ('fl_erase4k_ram','fl_prog_ram','ota_erase(', 'ota_prog(',
                          'flash_erase(', 'flash_program('):
            need(forbidden not in bridge,'physical NOR primitive added: '+forbidden)
        tail=len(app)-len(app.rstrip(b'\xff'))
        need(tail>=16384,'protected 16KiB application reserve violated')
        need('RESULT: OUTER/BOOT PREFLIGHT PASS' in PREFLIGHT.read_text(),
             'boot and recovery preflight did not pass')
        need(RESOURCE.is_file(),'actual linked-resource report missing')
        report='\n'.join([
            'FM-1_786 / B-BOY STAGE P — PHYSICAL LINK OF POWER-FAIL JOURNAL (REVIEW ONLY)',
            'NOT APPROVED FOR INSTALL: STORAGE OWNERSHIP NOT YET PROVEN.',
            'The complete BBJ2 2-copy 16KiB journal C implementation is included in linked source.',
            'HOME tap SAVE -> BBP1 snapshot -> journal engine; long SAVE -> journal restore -> Stage D recall.',
            'JOURNAL IO vtable BASE=UNASSIGNED, READ=NULL, ERASE=NULL, PROGRAM=NULL.',
            'NO physical flash writes. Power-cycle recall still unavailable on this candidate.',
            'Factory original IDs retained: 50; historical project IDs protected by Lean50 validation.',
            '50-preset, A/B/C custom ROM and original ten-bass-preset bank inherited from installed FM785.',
            'Source lineage reversed exactly to user-hardware-tested FM-1_785.',
            'New firmware product identity: '+stagep.PRODUCT,
            'Full journal main C SHA256: '+TARGET_MAIN_SHA,
            'Final FWSC SHA256: '+hashlib.sha256(firmware).hexdigest(),
            'Linked app all-FF tail: '+str(tail)+' (protected reserve 16384)',
            'Hardware-generated resources: '+RESOURCE.read_text().strip().replace('\n',' | '),
            'Hardware original sample-bank replay, CRC, FWSC, recovery and JLFS guards: inherited.',
            'Host journal power-cut tests: run separately through scripts/run-stageP-fm786-macos.sh.',
            '', '--- INHERITED LEAN50 BUILD REPORT ---', LEGACY_REPORT.read_text(),
        ])+'\n'
        OUT.write_bytes(firmware);REPORT.write_text(report)
        with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
            for p in (OUT,REPORT,PREFLIGHT,RESOURCE,GEN/'bboy_beta43.c',GEN/'bb71_stage_d.c',
                      GEN/'bbn_journal.c',GEN/'bbn_persistence_bridge.c',
                      Path(__file__),Path(stagep.__file__),Path(core.__file__),Path(carry.__file__)):
                need(p.is_file(),'required proof file missing '+str(p))
                z.write(p,p.name)
        with zipfile.ZipFile(BUNDLE) as z:
            need(z.testzip() is None and z.read(OUT.name)==firmware,
                 'final review archive integrity mismatch')
        print('FM-1_786 STAGE P: JOURNAL LINKED, COMPILATION/PREFLIGHT PASSED.')
        print('FLASH WRITES DISABLED; DO NOT INSTALL THIS REVIEW BUILD.')
        print('UPLOAD:',BUNDLE)
    except BaseException:
        for p in (OUT,REPORT,BUNDLE):p.unlink(missing_ok=True)
        raise
    finally:
        lean.patch_main=previous_patch
        lean.shadow_main_with_original=previous_shadow
        lean.TARGET_MAIN_SHA=previous_sha
        reloc.bound_move_bank=previous_reloc
        old_core.build=previous_build
        original_bridge.TARGET=previous_bridge_target
        for n,v in old_legacy.items():setattr(legacy,n,v)
        for n,v in old_base.items():setattr(old_core,n,v)
        for n,v in old_core_output.items():setattr(core,n,v)

if __name__=='__main__':build()
