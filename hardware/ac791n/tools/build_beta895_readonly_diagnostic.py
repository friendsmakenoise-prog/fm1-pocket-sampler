#!/usr/bin/env python3
"""Build an FM-1_784 read-only DIAGNOSTIC review candidate via inherited FM-1_783 toolchain.

Mac offline toolchain only. NEVER runs MIDI, USB, upload, erase or flash.
Build output is UNSAFE TO INSTALL until separately independently linked-audited.
"""
from __future__ import annotations
import hashlib,os,zipfile
from pathlib import Path
import build_beta891_home_save as parent
import build_beta721_musical_sync as musical
import build_beta86_gaptrim as gap_builder
import beta895_fullflash_readonly_controls as ctl

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
GEN=musical.GENERATED
PARENT_FW=BUILD/'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
PARENT_FW_SHA='7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3'
PARENT_STAGE_G_SHA='ee813efd7f42842eadc554d52c43b9f9608d7aac758c906c56bdee3cfe88e662'
PARENT_SAVE_SHA='c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c'
DIAG_MAIN_SHA='a25ad8f5f3fb9ae559e233949a96ccb080c83956f13e210337693d7f46444a59'
DIAG_STAGE_G_SHA=ctl.DIAG_SERVICE_SHA
BUILD_PREFIX='Beta895_FullFlash_ReadOnly'
OUT=BUILD/'FM1_BBoy_Beta895_FM-1_784_DIAGNOSTIC_REVIEW_ONLY.fwsc'
REPORT=BUILD/(BUILD_PREFIX+'_Build_Report.txt')
PREFLIGHT=BUILD/(BUILD_PREFIX+'_Preflight.txt')
BUNDLE=BUILD/(BUILD_PREFIX+'_Review_Bundle.zip')

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()

def run():
    if not PARENT_FW.is_file() or digest(PARENT_FW)!=PARENT_FW_SHA:
        raise RuntimeError('STOP: independently audited FM-1_783 recovery baseline is missing/modified')
    source_path=GEN/'bboy_beta43.c'
    svc_path=GEN/'bb71g_gap_read.c'
    save=parent.save
    original_save_patch=save.patch
    original_save_shadow=save.shadow
    orig_sha=save.TARGET_SHA
    orig_save_target=save.TARGET
    orig_parent_target=parent.TARGET
    original_gap_patch=gap_builder.gaptrim.patch_gap
    original_gap_shadow=gap_builder.gaptrim.shadow_gap
    old_paths={k:getattr(parent,k) for k in ('OUT','REPORT','PREFLIGHT','BUNDLE')}
    diag_service_called=[0]

    def make_main(s781):
        previous=save.TARGET_SHA
        try:
            save.TARGET_SHA=orig_sha
            s783=original_save_patch(s781)
        finally:save.TARGET_SHA=previous
        s784=ctl.patch_main(s783)
        if sha(s784)!=DIAG_MAIN_SHA:raise RuntimeError('STOP: diagnostic C digest mismatch')
        return s784

    def undo_main(s784):
        if sha(s784)!=DIAG_MAIN_SHA:raise RuntimeError('STOP: unexpected diagnostic main source')
        s783=ctl.unpatch_main(s784)
        previous=save.TARGET_SHA
        try:
            save.TARGET_SHA=orig_sha
            return original_save_shadow(s783)
        finally:save.TARGET_SHA=previous

    # The Beta86 source materialiser owns the generated Stage G include.
    # Hook it (not build_app) so the diagnostic is in place BEFORE compilation.
    diagnostic_gap_patch, diagnostic_gap_shadow = ctl.make_service_transform(
        original_gap_patch, original_gap_shadow, diag_service_called)

    for p in (OUT,REPORT,PREFLIGHT,BUNDLE):p.unlink(missing_ok=True)
    try:
        parent.TARGET=ctl.VERSION
        save.TARGET=ctl.VERSION
        save.TARGET_SHA=DIAG_MAIN_SHA
        save.patch=make_main
        save.shadow=undo_main
        gap_builder.gaptrim.patch_gap=diagnostic_gap_patch
        gap_builder.gaptrim.shadow_gap=diagnostic_gap_shadow
        for k,p in [('OUT',OUT),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)]:
            setattr(parent,k,p)
        parent.main()
        if diag_service_called[0]!=1:raise RuntimeError('STOP: diagnostic include was not generated before link')
        if not all(p.is_file() for p in (OUT,REPORT,PREFLIGHT,BUNDLE)):
            raise RuntimeError('STOP: missing complete review outputs')
        if sha(source_path.read_text())!=DIAG_MAIN_SHA or sha(svc_path.read_text())!=DIAG_STAGE_G_SHA:
            raise RuntimeError('STOP: reviewed diagnostic files were modified after link')
        if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in PREFLIGHT.read_text():
            raise RuntimeError('STOP: inherited boot integrity preflight missing')
        from beta71_stage_d_finalize import inspect
        _,_,_,_,app=inspect(OUT.read_bytes(),ctl.VERSION)
        for marker in ['BBOY GAP READONLY 71 STAGE G','BBOY FULL FLASH READ ONLY 895','BB783 SAVE HOME RAM SNAPSHOT 783',
                       'BBOY USB PROJECT SYNC BETA72','BBOY RAM MUSICAL STATE 71 STAGE D']:
            if app.count(marker.encode())!=1:raise RuntimeError('STOP: linked marker absent/duplicated: '+marker)
        inherited=REPORT.read_text()
        summary='\n'.join([
            'FM-1 B-BOY BETA 8.9.5 / FM-1_784 — FULL-FLASH READ-ONLY DIAGNOSTIC — REVIEW ONLY',
            'NO HARDWARE INSTALLATION APPROVED. INDEPENDENT LINKED ELF/BINARY/AUDIO AUDIT REQUIRED.',
            'Physical flash access: read-only request 0x06, response 0x46, fixed 32B at any address 0..0xFFFFF.',
            'REQUIRES app USB RECOVERY mode; no read in normal performance mode.',
            'Existing stock OTA update writer and its 0xE0000..0xE5000 allowlist are UNCHANGED.',
            'Normal application project persistence still BLOCKED; this is a temporary backup tool only.',
            'Original independently audited FM-1_783 SHA256: '+PARENT_FW_SHA,
            'Generated main read-only diagnostic SHA256: '+DIAG_MAIN_SHA,
            'Generated Stage G fullflash read service SHA256: '+DIAG_STAGE_G_SHA,
            'Candidate FWSC SHA256: '+digest(OUT),
            'Restore FM-1_783 ONLY using existing verified M-UPGRADE route after offline backup checks.',
            'Mac USB backup must be double-read and byte-identical; keep dumps private.',
            'STOCK UPDATER ERASE/OWNERSHIP STILL UNKNOWN; NO PERSISTENT FLASH WRITES AUTHORIZED.',
            '', '--- Inherited build report: historical 783 headers are superseded by Stage M ---', inherited,
        ])+'\n'
        REPORT.write_text(summary)
        temp=BUNDLE.with_suffix('.repack')
        try:
            with zipfile.ZipFile(BUNDLE) as zi,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as zo:
                names=set()
                for item in zi.infolist():
                    if item.filename in names:raise RuntimeError('STOP: duplicate review member')
                    names.add(item.filename)
                    b=(REPORT.read_bytes() if item.filename==REPORT.name else
                       svc_path.read_bytes() if item.filename=='bb71g_gap_read.c' else zi.read(item.filename))
                    zo.writestr(item,b)
                if 'bb71g_gap_read.c' not in names:raise RuntimeError('STOP: generated service not bundled')
                for path in [Path(__file__),Path(ctl.__file__)]:
                    if path.name not in names:zo.write(path,path.name)
            os.replace(temp,BUNDLE)
        finally:temp.unlink(missing_ok=True)
        with zipfile.ZipFile(BUNDLE) as z:
            if z.testzip() is not None or z.read(OUT.name)!=OUT.read_bytes() or z.read('bb71g_gap_read.c')!=svc_path.read_bytes():
                raise RuntimeError('STOP: incomplete/stale diagnostic bundle')
        print('OFFLINE REVIEW BUILD ONLY. NO FLASH INSTALLATION APPROVED.')
        print('FULLFLASH SERVICE AND BIN MARKER PINNED:',ctl.VERSION)
        print('OUTPUT:',BUNDLE)
    except BaseException:
        for p in (OUT,REPORT,PREFLIGHT,BUNDLE):p.unlink(missing_ok=True)
        raise
    finally:
        save.patch=original_save_patch
        save.shadow=original_save_shadow
        save.TARGET_SHA=orig_sha
        save.TARGET=orig_save_target
        parent.TARGET=orig_parent_target
        gap_builder.gaptrim.patch_gap=original_gap_patch
        gap_builder.gaptrim.shadow_gap=original_gap_shadow
        for k,v in old_paths.items():setattr(parent,k,v)

if __name__=='__main__':run()
