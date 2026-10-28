#!/usr/bin/env python3
"""FM-1_788 / Stage U: link BBP2 compact SAVE/LOAD and A/B journal.

Strict hardware-tested FM-1_785 source, sample/boot pinning.
Legacy sector journal excluded. Storage callbacks bound but hardware writes LOCKED.
Review-only: no device/USB/NOR actions or firmware installation.
"""
from __future__ import annotations
import hashlib,zipfile,subprocess,sys
from pathlib import Path
import build_beta897_lean50 as legacy
import beta897_lean50_controls as lean
import beta897_lean50_relocation as reloc
import build_beta896_project_bridge as old_core
import beta896_persistence_controls as original_bridge
import build_beta900_stageu_core as core
import beta900_stageu_controls as stagep
import beta898_stagep_carry as carry
from beta71_stage_d_finalize import inspect

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'; GEN=old_core.GEN
OUT=BUILD/'FM1_BBoy_Beta900_FM-1_788_SECTOR_JOURNAL_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta900_FM788_Sector_Journal_Build_Report.txt'
PREFLIGHT=BUILD/'Beta900_FM788_Sector_Journal_Preflight.txt'
BUNDLE=BUILD/'Beta900_FM788_Sector_Journal_Review_Bundle.zip'
RESOURCE=BUILD/'Beta896_FM785_Resource_Measurement.txt'
PINNED_785_SHA='52e47ba37342687087be822f2807794412bc3022848a4eb202df4e1fca1588f3'
PARENT_FW=BUILD/'FM1_BBoy_Beta897_FM-1_785_LEAN50_REVIEW_ONLY.fwsc'
PATCH_ROOT=ROOT/'hardware/ac791n/project'
CORE_REPORT=BUILD/'Beta900_FM788_Inner_Build_Report.txt'
CORE_OUT=BUILD/'FM1_BBoy_Beta900_Inner_FM-1_788.fwsc'
CORE_ZIP=BUILD/'Beta900_FM788_Inner_Review_Bundle.zip'
LEGACY_OUT=BUILD/'FM1_BBoy_Beta900_Intermediate_FM-1_788.fwsc'
LEGACY_REPORT=BUILD/'Beta900_FM788_Intermediate_Report.txt'
LEGACY_BUNDLE=BUILD/'Beta900_FM788_Intermediate_Review_Bundle.zip'
TARGET_MAIN_SHA=stagep.sha(stagep.patch_main(
    __import__('zlib').decompress((ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib').read_bytes()).decode()))

def need(ok,msg):
    if not ok:raise RuntimeError('STOP: FM-1_788 '+msg)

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
        need(app.count(stagep.PRODUCT.encode())==2,'new 788 identity missing or duplicated')
        need(app.count(stagep.NEW_MARKER.encode())==1 and app.count(stagep.STORAGE_MARKER.encode())==1,'compact and storage markers missing/duplicated')
        need(b'BBP2' in app,'compact record decoder/encoder did not survive link')
        need(app.count(b'BB785 PERSISTENCE BRIDGE SAFE RAM 785')==1,
             'previous HOME SAVE lineage marker removed')
        need(app.count(b'BB89 FULL FX PROJECT RECALL 782')==1 and
             app.count(b'BBOY COMPLETE MUSICAL ARP 721')==1 and
             app.count(b'BB783 SAVE HOME RAM SNAPSHOT 783')==1,
             'musical project/FX/ARP marker missing')
        src=(GEN/'bboy_beta43.c').read_text()
        need(stagep.sha(src)==TARGET_MAIN_SHA and stagep.shadow_main(src) and
             '#include "bbp2_compact.c"' in src,'compact bridge not generated from pinned 785 source')
        # This is a locked review build: retain the OTA-only write window
        # exactly. Project-sector rights are NOT granted until ownership,
        # recovery and updater retention have been independently established.
        need(src.count(stagep.LEGACY_FLASH_GATE)==1 and
             stagep.STAGEU_FLASH_GATE not in src and
             src.count('if (!FL_IN(off, 0x1000u, 0x000E0000u, 0x000E5000u)')==1 and
             src.count('if (!FL_IN(off, n, 0x000E0000u, 0x000E5000u)')==1,
             'OTA-only physical write gate or updater wrapper altered')
        bridge=(GEN/'bbt_persistence_bridge.c').read_text()
        need('volatile bb787_io_t bb787_io = { 0, bbu_device_read, bbu_device_write }' in bridge,
             'storage callbacks not linked in candidate')
        adapter=(GEN/'bbu_flash_adapter.c').read_text()
        need('static volatile uint8_t bbu_write_enabled=0u' in adapter and
             '#error "STOP: Stage U is review-only' in adapter and
             'BBU_BASE,BBU_END' in adapter,
             'physical write lock or narrow-region guard missing')
        need('bbp2_encode_sections(' in bridge and
             'bbp2_rehydrate_inplace(' in bridge and
             'bb71_restore_snapshot(notes)' in bridge,
             'real compact SAVE/LOAD handoff missing')
        need('bbn_journal.c' not in src and 'bbn_save(' not in bridge,
             'obsolete raw NOR journal still linked')
        need('#include "bbu_sector_journal.c"' in src and '#include "bbu_flash_adapter.c"' in src,
             'real hardware storage sources not included')
        for forbidden in ('fl_erase4k_ram','fl_prog_ram','ota_erase(', 'ota_prog(',
                          'flash_erase(', 'flash_program(', 'syscfg_write('):
            need(forbidden not in bridge,'physical storage primitive added: '+forbidden)
        tail=len(app)-len(app.rstrip(b'\xff'))
        need(tail>=16384,'protected 16KiB application reserve violated')
        need('RESULT: OUTER/BOOT PREFLIGHT PASS' in PREFLIGHT.read_text(),
             'boot and recovery preflight did not pass')
        need(RESOURCE.is_file(),'actual linked-resource report missing')
        report='\n'.join([
            'FM-1_788 / B-BOY STAGE U — ACTUAL BBP2 + A/B JOURNAL LINK (REVIEW ONLY)',
            'NOT FOR INSTALL. FOUR project sectors still unallocated: 0xA0000..0xA4000.',
            'Stage S compact codec + Stage U A/B sector store compiled (2 copies x 8192B).',
            'HOME SAVE calls compact encoder and bound storage callback; write gate remains 0.',
            'HOME LOAD can read valid stored BBP2 and invokes full musical-state recall.',
            'OTA-only physical NOR write gate UNCHANGED; project-sector write permission NOT granted.',
            'RAM HOME SAVE and Companion legacy BBP1 unchanged; all physical writes BLOCKED.',
            'Legacy sample bank identity retained for current projects; migration still required before bank swaps.',
            'New firmware identity: '+stagep.PRODUCT,
            'Source lineage reversed exactly to physical FM-1_785.',
            'Final FWSC SHA256: '+hashlib.sha256(firmware).hexdigest(),
            'Linked app all-FF tail: '+str(tail)+' (protected reserve 16384)',
            'Build resources: '+RESOURCE.read_text().strip().replace('\n',' | '),
            'SLOOP GPL-3 HAL routines reused; no copied upstream source distributed in patch.',
            'Do NOT flash until independent link/size/address audit.',
            '', '--- INHERITED BUILD REPORT ---', LEGACY_REPORT.read_text(),
        ])+'\n'
        OUT.write_bytes(firmware);REPORT.write_text(report)
        with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
            for p in (OUT,REPORT,PREFLIGHT,RESOURCE,GEN/'bboy_beta43.c',GEN/'bb71_stage_d.c',
                      GEN/'bbp2_compact.c',GEN/'bbp2_compact.h',GEN/'bbt_persistence_bridge.c',
                      GEN/'bbu_sector_journal.h',GEN/'bbu_sector_journal.c',GEN/'bbu_flash_adapter.c',
                      Path(__file__),Path(stagep.__file__),Path(core.__file__),Path(carry.__file__)):
                need(p.is_file(),'required proof file missing '+str(p))
                z.write(p,p.name)
        with zipfile.ZipFile(BUNDLE) as z:
            need(z.testzip() is None and z.read(OUT.name)==firmware,
                 'final review archive integrity mismatch')
        print('FM-1_788 STAGE U: A/B SECTOR JOURNAL LINKED, COMPILATION/PREFLIGHT PASSED.')
        print('FLASH WRITES LOCKED; DO NOT INSTALL THIS REVIEW BUILD.')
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
