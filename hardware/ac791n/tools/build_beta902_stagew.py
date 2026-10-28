#!/usr/bin/env python3
"""FM-1_790: real flash LOAD precedence fix, ELF artifact, strict 789 link gates.
Build-only. WRITE CAPABLE; review before any installation.
"""
from __future__ import annotations
from pathlib import Path
import hashlib,zipfile,zlib,re,os,subprocess
import build_beta901_stagev as previous
import beta901_stagev_controls as v
import beta902_stagew_controls as w

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
GEN=ROOT/'hardware/ac791n/build/beta43_src'
FW=BUILD/'FM1_BBoy_Beta902_FM-1_790_FLASH_LOAD_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta902_FM790_Flash_Load_Build_Report.txt'
BUNDLE=BUILD/'Beta902_FM790_Flash_Load_Review_Bundle.zip'
ELF=BUILD/'bboy_beta43.elf'
BIN=BUILD/'bboy_beta43.bin'

def sha(data):return hashlib.sha256(data).hexdigest()
def require(ok,msg):
    if not ok:raise RuntimeError('STOP: Stage W '+msg)

def build():
    BUILD.mkdir(parents=True,exist_ok=True)
    old_patch=v.patch_main;old_shadow=v.shadow_main;old_product=v.PRODUCT
    old_sha=previous.TARGET_MAIN_SHA
    old_outputs={name:getattr(previous,name) for name in ('OUT','REPORT','BUNDLE')}
    # Exact fixture is part of our Stage T source lineage.
    fixture=ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib'
    require(fixture.is_file(),'missing pinned FM-1_785 source fixture')
    original=zlib.decompress(fixture.read_bytes()).decode('utf-8')
    stagev=old_patch(original)
    promoted=w.promote(stagev)
    require(w.demote(promoted)==stagev and old_shadow(stagev)==original,
            'source patch not strictly reversible to 785')
    # Fail closed on stale linker results: only a fresh ELF+BIN may be bundled.
    for p in (FW,REPORT,BUNDLE,ELF,BIN):p.unlink(missing_ok=True)
    def patched(s):return w.promote(old_patch(s))
    def shadowed(s):return old_shadow(w.demote(s))
    try:
        v.patch_main=patched;v.shadow_main=shadowed;v.PRODUCT=w.PRODUCT
        previous.TARGET_MAIN_SHA=sha(promoted.encode('utf-8'))
        previous.OUT=FW;previous.REPORT=REPORT;previous.BUNDLE=BUNDLE
        # Runs every preexisting Stage V JieLi linker, banking, RAM, boot,
        # OTA-only gate, and protected 16KiB reserve check.
        previous.build()
        require(FW.is_file() and REPORT.is_file() and BUNDLE.is_file(),
                'full inherited JieLi build did not finish')
        require(ELF.is_file() and BIN.is_file() and ELF.read_bytes()[:4]==b'\x7fELF',
                'missing fresh JieLi ELF or compiled app binary')
        src=(GEN/'bboy_beta43.c').read_text()
        bridge=(GEN/'bbt_persistence_bridge.c').read_text()
        require(src==promoted and shadowed(src)==original,
                'wrong or non-reversible linked main source')
        require(bridge==(ROOT/'hardware/ac791n/project/bbt_persistence_bridge.c').read_text(),
                'wrong compiled LOAD bridge source')
        require('if(!bb71_record_valid &&' not in bridge and
                'bb71_record_valid=0u;bb71_record_size=0u;' in bridge and
                'bb71_restore_snapshot(notes);' in bridge and
                'BB790 FLASH LOAD ALWAYS STORAGE 790' in bridge,
                'FLASH LOAD priority and failure handling missing')
        require('LOAD FAILED' in src and 'FLASH LOADED' in src,
                'HOME LOAD status missing from compiled source')
        from beta71_stage_d_finalize import inspect
        _,_,_,_,app=inspect(FW.read_bytes(),w.PRODUCT)
        require(app.count(w.PRODUCT.encode())==2 and
                app.count(b'BB790 FLASH LOAD ALWAYS STORAGE 790')==1 and
                app.count(v.STORAGE_MARKER.encode())==1,
                'linked 790 identity, LOAD or bounded store marker missing')
        tail=len(app)-len(app.rstrip(b'\xff'))
        require(tail>=16384,'protected 16KiB reserve violated')
        # The object dump is produced using the exact pinned JieLi toolchain.
        tc=previous.old_core.musical.b699.base.base.tc
        symbols=tc('common/bin/objdump','-t',ELF)
        for name in ('bbu_erase4k_ram','bbu_prog_ram'):
            rows=[line for line in symbols.splitlines() if re.search(r'\b'+name+r'$',line)]
            require(rows and all('.ram_text' in line for line in rows),
                    'NOR routine absent from RAM section: '+name)
        manifest='\n'.join([
          'FM-1_790 STAGE W — EXPERIMENTAL, WRITE-CAPABLE, NOT INSTALL APPROVED',
          'Linked FWSC SHA256: '+sha(FW.read_bytes()),
          'Linked ELF SHA256: '+sha(ELF.read_bytes()),
          'Compiled app BIN SHA256: '+sha(BIN.read_bytes()),
          'Linked main source SHA256: '+sha(src.encode()),
          'Project bridge source SHA256: '+sha(bridge.encode()),
          'NOR routines verified in .ram_text: bbu_erase4k_ram / bbu_prog_ram',
          'Protected reserve bytes: '+str(tail),
          'HOME HOLD SAVE: always explicit FLASH LOAD; no silent RAM fallback.',
          'LOAD failure: no musical-state apply, displays LOAD FAILED.',
          'RAM snapshot may be invalidated by unsuccessful explicit flash recall.',
          'Flash window 0xA0000..0xA3FFF remains manufacturer VM-owned.',
          'No installation approval or update retention guarantees.',
        ])+'\n'
        parent_report=REPORT.read_text()
        REPORT.write_text(manifest+'\n--- Inherited Stage V 790 build report ---\n'+parent_report)
        # Stage V bundle was already created. Add exact ELF, compiled app, symbols,
        # checksums, new source, and corrected report; no duplicate ZIP members.
        tmp=BUNDLE.with_suffix('.stagew.tmp')
        with zipfile.ZipFile(BUNDLE) as zin,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
            seen=set()
            replacements={REPORT.name:REPORT.read_bytes(),
                          'bbt_persistence_bridge.c':bridge.encode('utf-8')}
            for item in zin.infolist():
                require(item.filename not in seen,'duplicate member in parent bundle')
                seen.add(item.filename)
                zout.writestr(item,replacements.get(item.filename,zin.read(item.filename)))
            for filename,data in (('bboy_beta43.elf',ELF.read_bytes()),
                                  ('bboy_beta43.bin',BIN.read_bytes()),
                                  ('Beta902_JieLi_RAM_Symbols.txt',symbols.encode()),
                                  ('Beta902_Build_Fingerprints.txt',manifest.encode()),
                                  (Path(__file__).name,Path(__file__).read_bytes()),
                                  (Path(w.__file__).name,Path(w.__file__).read_bytes())):
                require(filename not in seen,'duplicate extra ZIP member: '+filename)
                seen.add(filename);zout.writestr(filename,data)
        os.replace(tmp,BUNDLE)
        with zipfile.ZipFile(BUNDLE) as z:
            require(z.testzip() is None and z.read(FW.name)==FW.read_bytes() and
                    z.read('bboy_beta43.elf')==ELF.read_bytes() and
                    z.read(REPORT.name)==REPORT.read_bytes(),
                    'final review ZIP integrity mismatch')
        print('STAGE W / FM-1_790: LINKED FLASH LOAD AMENDMENT + ELF BUNDLE PASS')
        print('WRITE-CAPABLE REVIEW ONLY; DO NOT INSTALL WITHOUT INDEPENDENT RISK APPROVAL.')
        print('UPLOAD:',BUNDLE)
    except BaseException:
        for p in (FW,REPORT,BUNDLE):p.unlink(missing_ok=True)
        raise
    finally:
        v.patch_main=old_patch;v.shadow_main=old_shadow;v.PRODUCT=old_product
        previous.TARGET_MAIN_SHA=old_sha
        for name,val in old_outputs.items():setattr(previous,name,val)
if __name__=='__main__':build()
