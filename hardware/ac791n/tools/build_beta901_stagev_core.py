#!/usr/bin/env python3
"""Stage V FM-1_789 inner JieLi build, write-capable experimental journal.

No tool communicates with a device. Output requires independent binary audit,
full off-device backup and explicit acceptance of OEM VM collision risks.
"""
from __future__ import annotations
import hashlib,os,shutil,zlib,zipfile
from pathlib import Path
import build_beta891_home_save as parent
import build_beta721_musical_sync as musical
import beta891_home_save_controls as save
import beta896_persistence_controls as ctl
from beta71_stage_d_finalize import inspect

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
PROJECT=ROOT/'hardware/ac791n/project'
GEN=musical.GENERATED
PREFIX='Beta896_FM785_SafeBridge'
OUT=BUILD/'FM1_BBoy_Beta896_FM-1_785_SAFE_BRIDGE_REVIEW_ONLY.fwsc'
REPORT=BUILD/(PREFIX+'_Build_Report.txt')
PREFLIGHT=BUILD/(PREFIX+'_Preflight.txt')
BUNDLE=BUILD/(PREFIX+'_Review_Bundle.zip')
FIXTURE=ROOT/'tests/fixtures/beta891_fm781_main.c.zlib'
SOURCE_FILES=('bbp2_compact.h','bbp2_compact.c','bbt_persistence_bridge.c',
              'bbu_sector_journal.h','bbu_sector_journal.c','bbu_flash_adapter.c')
PARENT_FW=BUILD/'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
PARENT_SHA='7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3'

def sha(x:bytes)->str:return hashlib.sha256(x).hexdigest()
def require(v,msg):
    if not v:raise RuntimeError('STOP: '+msg)

def build():
    BUILD.mkdir(parents=True,exist_ok=True)
    require(PARENT_FW.is_file() and sha(PARENT_FW.read_bytes())==PARENT_SHA,
            'audited FM-1_783 recovery firmware missing or changed')
    require(FIXTURE.is_file(),'pinned FM-1_781 generation fixture missing')
    original_main=zlib.decompress(FIXTURE.read_bytes()).decode('utf-8')
    orig_save_patch=save.patch;orig_save_shadow=save.shadow
    original_target_sha=save.TARGET_SHA
    original_target=save.TARGET
    original_parent_target=parent.TARGET
    original_regen=musical.regen
    # Observe *actual* JieLi compilation resources, never relax the inherited gate.
    seed=musical.b699.base.SEED
    old_app=seed['build_app']
    prior={k:getattr(parent,k) for k in ('OUT','REPORT','PREFLIGHT','BUNDLE')}

    main783=orig_save_patch(original_main)
    require(ctl.sha(main783)==ctl.BASE_SHA,'pinned FM-1_783 main fixture contract changed')
    main785=ctl.patch(main783)
    require(ctl.shadow(main785)==main783,'source transform did not reverse')
    target_sha=ctl.sha(main785)
    # The inherited SAVE builder consults this for source and linked audits.
    # Derive it from the independently stored *audited* FM-1_781 fixture.
    def patch_source(source781):
        prior_sha=save.TARGET_SHA
        try:
            save.TARGET_SHA=original_target_sha
            previous=orig_save_patch(source781)
        finally:save.TARGET_SHA=prior_sha
        updated=ctl.patch(previous)
        require(ctl.sha(updated)==target_sha,'generated 785 digest mismatch')
        return updated
    def shadow_source(source785):
        require(ctl.sha(source785)==target_sha,'unexpected generated 785 source')
        prior_sha=save.TARGET_SHA
        try:
            save.TARGET_SHA=original_target_sha
            return orig_save_shadow(ctl.shadow(source785))
        finally:save.TARGET_SHA=prior_sha
    def measured_app():
        app,meta=old_app()
        chain=musical.b699.b698.b697.b694.b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
        spare=musical.b699.base.base.STOCK_APP_SLOT-len(app)
        report=(f'JieLi app free tail before bank repackage: {spare} / {chain.MIN_FREE_APP} required\n'
                f'JieLi RAM data+bss: {meta["ram_data_bss"]} / {chain.MAX_RAM_DATA}\n'
                f'JieLi fast-code RAM: {meta["ram_text"]} / {chain.MAX_RAM_FAST}\n')
        (BUILD/'Beta896_FM785_Resource_Measurement.txt').write_text(report)
        print(report,end='')
        return app,meta
    def materialise():
        result=original_regen()
        for name in SOURCE_FILES:
            src=PROJECT/name;dst=GEN/name
            require(src.is_file() and not src.is_symlink(),'missing/unsafe compact source '+name)
            shutil.copyfile(src,dst)
            result[name]=sha(dst.read_bytes())
        return result

    try:
        for path in (OUT,REPORT,PREFLIGHT,BUNDLE,BUILD/'Beta896_FM785_Resource_Measurement.txt'):
            path.unlink(missing_ok=True)
        save.patch=patch_source
        save.shadow=shadow_source
        save.TARGET_SHA=target_sha
        save.TARGET=ctl.TARGET
        parent.TARGET=ctl.TARGET
        musical.regen=materialise
        seed['build_app']=measured_app
        for k,path in (('OUT',OUT),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)):
            setattr(parent,k,path)
        parent.main()
        require(all(x.is_file() for x in (OUT,REPORT,PREFLIGHT,BUNDLE)),
                'incomplete firmware review outputs')
        require(ctl.sha((GEN/'bboy_beta43.c').read_text())==target_sha,
                'Stage V source bridge not in generated linked source')
        # This build must NOT import Stage M's diagnostic read service.
        service=(GEN/'bb71g_gap_read.c').read_text()
        require('BBOY FULL FLASH READ ONLY 895' not in service,
                'Stage M diagnostic not removed from performance candidate')
        bridge=(GEN/'bbt_persistence_bridge.c').read_text()
        require('volatile bb787_io_t bb787_io = { 0, bbu_device_read, bbu_device_write }' in bridge,
                'real journal callbacks missing')
        adapter=(GEN/'bbu_flash_adapter.c').read_text()
        require('#define BBU_EXPERIMENTAL_VM_WRITE 1' in adapter and
                'static RAMFN int bbu_erase4k_ram' in adapter and
                'static RAMFN int bbu_prog_ram' in adapter and
                'BBU_BASE != 0x000A0000u' in adapter and
                'BBU_END != 0x000A4000u' in adapter,
                'experimental separate project RAM NOR driver missing or unbounded')
        require('#include "bbp2_compact.c"' in (GEN/'bboy_beta43.c').read_text(),
                'compact Stage S codec absent from linked source')
        require('bbp2_encode_sections(' in bridge and 'bbp2_rehydrate_inplace(' in bridge,
                'compact save/load handoff is incomplete')
        require('RESULT: OUTER/BOOT PREFLIGHT PASS' in PREFLIGHT.read_text(),
                'boot/recovery preflight did not pass')
        _,entries,_,jlfs,app=inspect(OUT.read_bytes(),ctl.TARGET)
        require(app.count(ctl.TARGET.encode())==2,
                'updater identity not new and unique FM-1_789')
        require(app.count(ctl.MARKER.encode())==1 and
                app.count(b'BB787 BBP2 COMPACT SAVE LOAD WIRED NO PHYSICAL STORAGE 787')==1,
                'inherited and new journal marker(s) not in linked application')
        require(app.count(b'BB783 SAVE HOME RAM SNAPSHOT 783')==1,
                'inherited HOME SAVE handler missing')
        require(app.count(b'BBOY FULL FLASH READ ONLY 895')==0,
                'temporary diagnostic incorrectly present in final app')
        # Treat the established 16 KiB reserve as a hard limit; do not trim it.
        free_tail=len(app)-len(app.rstrip(b'\xff'))
        require(free_tail>=16384,'firmware application free tail below 16-KiB reserve')
        inherited=REPORT.read_text()
        REPORT.write_text('\n'.join([
            'FM-1 B-BOY / FM-1_789 — EXPERIMENTAL WRITE-CAPABLE NOR PROJECT JOURNAL',
            'REVIEW ONLY: NOT FOR INSTALLATION UNTIL REAL ELFs, RAM, AND SAFETY REVIEW.',
            'Full flash Stage M diagnostic REMOVED (rebuilt from 783).',
            'HOME tap SAVE / hold SAVE: save/restore journal with verified flash status labels.',
            'ON-DEVICE PERSISTENCE: experimental NOR write backend LINKED; INDEPENDENT APPROVAL REQUIRED.',
            'Stage S BBP2 codec linked directly into SAVE/LOAD; callback writes to bounded dedicated driver.',
            'Experimental 0xA0000..0xA4000 remains OEM VM; blank != owned, update retention unproven.',
            'Unique updater identity: '+ctl.TARGET,
            'Journal for full 7616-byte songs, two-copy readback + commit, only experiment-enabled.',
            'FWSC SHA256: '+sha(OUT.read_bytes()),
            'Generated FM-1_789 main source SHA256: '+target_sha,
            'Program tail all-FF bytes: '+str(free_tail)+' (min 16384)',
            'A/B/C and historical SAVE, ARP, FX and USB retained via pinned parent.',
            '', '--- Inherited compilation and preflight results ---', inherited,
        ])+'\n')
        repack=BUNDLE.with_suffix('.repack')
        try:
            with zipfile.ZipFile(BUNDLE) as zin,zipfile.ZipFile(repack,'w',zipfile.ZIP_DEFLATED) as zout:
                seen=set()
                for info in zin.infolist():
                    require(info.filename not in seen,'duplicate bundle member')
                    seen.add(info.filename)
                    data=REPORT.read_bytes() if info.filename==REPORT.name else zin.read(info.filename)
                    zout.writestr(info.filename,data)
                for p in (Path(__file__),Path(ctl.__file__),*(GEN/x for x in SOURCE_FILES)):
                    if p.name not in seen:zout.write(p,p.name)
                if 'bboy_beta43.c' not in seen:zout.write(GEN/'bboy_beta43.c','bboy_beta43.c')
            os.replace(repack,BUNDLE)
        finally:repack.unlink(missing_ok=True)
        with zipfile.ZipFile(BUNDLE) as z:
            require(z.testzip() is None,'corrupted build bundle')
            require(z.read(OUT.name)==OUT.read_bytes(),'stale FWSC review payload')
            require(z.read(REPORT.name)==REPORT.read_bytes(),'stale review report')
        print('FM-1_789 EXPERIMENTAL NOR LINK BUILD PASS — WRITES PRESENT; NO FLASH APPROVAL')
        print('Candidate is write capable. DO NOT INSTALL until linked resource AND OEM VM collision-risk review.')
        print('UPLOAD:',BUNDLE)
    except BaseException:
        for path in (OUT,REPORT,PREFLIGHT,BUNDLE):path.unlink(missing_ok=True)
        raise
    finally:
        save.patch=orig_save_patch
        save.shadow=orig_save_shadow
        save.TARGET_SHA=original_target_sha
        save.TARGET=original_target
        parent.TARGET=original_parent_target
        musical.regen=original_regen
        seed['build_app']=old_app
        for k,value in prior.items():setattr(parent,k,value)

if __name__=='__main__':build()
