#!/usr/bin/env python3
"""BK9 / FM-1_808: factory-free three-slot NOR-only audio review candidate.

Source-only checks, native JieLi linker, and exact FM793 boot-geometry firmware
wrapper. NEVER communicates with hardware or runs firmware uploader. Always
review-only until independent binary audit and controlled owner approval.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/ac791n/build/stagebk9_factory_free'
NEW='FM-1_808'
MARK=b'STAGEBK9-FM808-FACTORY-FREE-ABC-NOR'
PARENT_SOURCE_SHA='7bd3585f2ae24a1be85f9ac1ed365c7134ba20d4aa10d48986a453488f6ac874'
PARENT_FW_SHA='a6b63e0e84219b40added25b76a899d29f59ff2b2ee0aa344a5c4daf1e249623'
FACTORY_SIZE=3*76800

def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,why):
    if not ok:raise RuntimeError('STOP BK9: '+why)
def replace_exact(s,a,b,name):
    check(s.count(a)==1,name+' anchor '+str(s.count(a))+' (need 1)')
    return s.replace(a,b,1)
def transform(bk8_src,frag):
    check('#include "stagebk8_nor_abc_playback.c"' in bk8_src,'audited BK8 parent include absent')
    check(frag.count(MARK.decode())==1,'BK9 fragment identity missing')
    check('BK9_CRC_A' not in frag,'A must not be pinned in production architecture')
    s=replace_exact(bk8_src,'#include "stagebk8_nor_abc_playback.c"',
                    '#include "stagebk9_nor_abc_playback.c"','BK8 include')
    s=s.replace('bk8_','bk9_').replace('BK8_','BK9_')
    # Delete the three complete literal factory audio arrays. Require each
    # precise anchored declaration and trailing closing brace only once.
    for slot in 'ABC':
        pat=rf'static const uint8_t BB420_SOURCE_{slot}\[BB_CHOP_BREAK_FRAMES\] = \{{\n.*?\n\}};\n'
        s,n=re.subn(pat,'',s,count=1,flags=re.S)
        check(n==1,'factory '+slot+' source declaration not exactly matched')
        pat2=rf'_Static_assert\(sizeof\(BB420_SOURCE_{slot}\).*?\);\n'
        s,n=re.subn(pat2,'',s,count=1,flags=re.S)
        check(n==1,'factory '+slot+' compile-time assertion not found')
    registry=(r'static const bbah_phrase_ref bbah_rom_phrases\[3\] '
              r'__attribute__\(\(used\)\) = \{\n.*?\n\};\n')
    s,n=re.subn(registry,'',s,count=1,flags=re.S)
    check(n==1,'factory sample routing table not uniquely matched')
    s=replace_exact(s,'typedef struct { const uint8_t *bytes; uint32_t frames; } bbah_phrase_ref;\n','', 'obsolete factory phrase descriptor')
    s=replace_exact(s,'    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];\n','', 'factory reader pointer')
    s=replace_exact(s,'    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;',
                    '    return 0xFFu; /* missing/invalid NOR is SILENT */',
                    'factory playback fallback')
    check('BB420_SOURCE_' not in s,'factory audio still referenced by source')
    check('bbah_rom_phrases' not in s and 'bbah_phrase_ref' not in s,
          'factory registry still linked')
    check(s.count('return 0xFFu; /* missing/invalid NOR is SILENT */')==1,
          'explicit silence fallback missing')
    check('track < BK9_N_SLOTS && bk9_slot_ready[track]' in s,
          'live NOR routing missing')
    check(s.count('bk9_check_slots_before_audio();')==1,'boot slot validation missing')
    check(s.count('#include "stagebk9_nor_abc_playback.c"')==1,'BK9 fragment lost')
    check(s.count('#include "stagebi_provisioner_service.c"')==1,
          'initial NOR provisioning lost')
    check(s.count('#include "stagebe_bbu_flash_adapter.c"')==1,
          'SAVE/LOAD lost')
    init=s.split('void fm1_cstart(void)',1)[1]
    calls=list(re.finditer(r'(?m)^[ \t]*bb_audio_init\(\);[ \t]*$',init))
    check(len(calls)==1,'actual boot bb_audio_init count changed')
    check(0<=init.find('if (boot_recovery_requested())')<init.find('bk9_check_slots_before_audio()')<calls[0].start(),
          'startup order invalid')
    return s

def inputs(root):
    sys.path.insert(0,str(root/'scripts'))
    import stagebk8_abc_first_audio as bk8
    orig,oldfrag=bk8.inputs(root)
    parent=bk8.transform(orig,oldfrag)
    check(sha(parent.encode())==PARENT_SOURCE_SHA,
          'known FM807 B/C-linked source parent unexpectedly changed')
    fw=root/'hardware/ac791n/build/stagebk8_abc_first_audio/FM1_BBoy_StageBK8_FM-1_807_ABC_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
    check(fw.is_file() and sha(fw.read_bytes())==PARENT_FW_SHA,
          'known working FM807 firmware reference missing or altered')
    fragment=(root/'hardware/ac791n/project/stagebk9_nor_abc_playback.c').read_text()
    return parent,fragment

def build(root,do_link):
    parent,frag=inputs(root)
    src=transform(parent,frag)
    out=root/'hardware/ac791n/build/stagebk9_factory_free';out.mkdir(parents=True,exist_ok=True)
    source_file=out/'StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c';source_file.write_text(src)
    report={
      'result':'SOURCE PREPARED — FACTORY-FREE NOR-ONLY — REVIEW ONLY',
      'source_parent':'FM-1_807 (all three user-heard custom samples)',
      'identity_planned':NEW,
      'source_sha256':sha(src.encode()),
      'source_parent_sha256':sha(parent.encode()),
      'factory_audio_source_bytes_removed':FACTORY_SIZE,
      'on_missing_invalid_sample':'SILENCE (u-law 0xFF)',
      'playback':'3 independent BBF1/CRC/raw-XIP validations at boot; same DMA routing',
      'sample_A_crc_policy':'dynamic from committed header; original A pin removed',
      'original_factory_streams':'NOT linked (enforced in actual linker and packager)',
      'SAVE_LOAD':'Stage BE adapter retained',
      'BBX2':'Original write-once, blank-slot initial provisioning retained',
      'sample_replacement':'NOT YET: existing service refuses nonblank slots',
      'firmware_update_can_erase_sample_A_B_C':True,
      'NO_FIRMWARE_FLASH_APPROVAL':True,
      'host_does_not_write_or_access_device':True,
    }
    if do_link:
        actual_link(root,out,source_file,report)
        (out/'StageBK9_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
        print('PASS: FM808 real JieLi linked FACTORY-FREE app (REVIEW ONLY)')
    (out/'StageBK9_Source_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: firmware source factory arrays removed; NOR/SAVE/BBX2 preserved')
    return report

def actual_link(root,out,source_file,report,*,extra_objects=(),startup_source=None,msfa_source=None):
    sys.path.insert(0,str(root/'hardware/ac791n/tools'))
    import build_beta01 as base
    p=root/'hardware/ac791n/project';gen=root/'hardware/ac791n/build/beta43_src'
    hal=root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
    srcdir=root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
    deps=[hal/'fm1_flash.h',hal/'fm1_xip.h',gen/'bboy_msfa_core.c',
          root/'hardware/ac791n/beta3/app.ld',
          root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',
          p/'stagebk9_nor_abc_playback.c']
    for path in deps:check(path.is_file(),'missing JieLi/toolchain file '+str(path))
    # Check on the user's actual installed Sloop HAL, not a web reference.
    h=(hal/'fm1_flash.h').read_text();x=(hal/'fm1_xip.h').read_text()
    for anchor in ('SFCENC_UNENC_L = FL_XIP(0x93000u)',
                   'SFCENC_UNENC_H = 0x07FFFFFFu','fl_plain_window_init(void)',
                   'static RAMFN int fl_read_ram('):
        check(anchor in h,'local Sloop flash HAL contract changed: '+anchor)
    check('0x02000000u + (uint32_t)(off) - 0x4000u' in x,
          'local physical -> XIP address mapping changed')
    flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
           '-I'+str(hal.relative_to(root)),'-I'+str(srcdir.relative_to(root)),
           '-I'+str(gen.relative_to(root)),'-I'+str(p.relative_to(root)),
           '-I'+str(out.relative_to(root))]
    base.tc('cc','-c',startup_source if startup_source is not None else root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
    for path,name in ((msfa_source if msfa_source is not None else gen/'bboy_msfa_core.c','bboy_msfa_core'),(source_file,'bboy_beta43')):
        base.tc('cc',*flags,'-c',path,'-o',out/(name+'.o'))
    elf=out/'StageBK9_FM808_REVIEW_ONLY.elf'
    base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
            out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o',*extra_objects,'-o',elf)
    syms=base.tc('common/bin/objdump','-t',elf)
    for sec in ('text','ram_text','data'):
        base.tc('common/bin/objcopy','-O','binary','-j','.'+sec,elf,out/(sec+'.bin'))
    app=bytearray((out/'text.bin').read_bytes())
    for sect,sym in (('ram_text','_rt_load'),('data','_data_load')):
        raw=(out/(sect+'.bin')).read_bytes()
        if raw:
            gap=base.symval(syms,sym)-base.APP_XIP-len(app)
            check(gap>=0,'ELF linked section overlap '+sect)
            app+=b'\xff'*gap+raw
    app+=b'\xff'*(-len(app)%4)
    ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
    fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
    check(app[:4]==bytes.fromhex('04818000'),'boot entry changed')
    check(len(app)<=581564-8192,
          f'app {len(app)} exceeds fixed layout with 8KiB reserve')
    check(ram<=98304 and fast<=24576,f'RAM {ram}, fastRAM {fast} limit exceeded')
    for mark in (MARK,b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED',
                 b'STAGEAZ803-ABC-REHEARSAL',b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000'):
        check(app.count(mark)==1,'original functionality marker absent/duplicate '+repr(mark))
    check(app.count(b'FM-1_994')==2,'compiler identities changed')
    # Hard gate: NO 76,800-byte source/factory played sample may survive.
    from stageaz_verify_audio import audio_by_name
    arrays=audio_by_name(root/'hardware/ac791n/reference/FM793_verified_source.c')
    import stagebe_package as legacy
    parent=(root/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
    sys.path.insert(0,str(root/'scripts'))
    import stageaz_fwsc as f
    _,rr=f.parse(parent,'FM-1_793')
    plain=f.decrypt_flash(rr[0]['raw'])
    for slot,data in arrays.items():
        check(app.count(data)==0,'original source '+slot+' survived linked app')
        offset,digest=legacy.CARRIED[slot]
        raw=plain[legacy.APP+offset:legacy.APP+offset+76800]
        check(sha(raw)==digest,'original played bank '+slot+' parent mismatch')
        check(app.count(raw)==0,'original played bank '+slot+' survived linked app')
    app=bytes(app)
    file=out/'StageBK9_FM808_APP_LINK_ONLY.bin';file.write_bytes(app)
    report.update(result='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
                  linked_app_bytes=len(app),linked_app_sha256=sha(app),
                  linked_elf_sha256=sha(elf.read_bytes()),
                  app_padding_bytes=581564-len(app),app_margin_above_8K=581564-8192-len(app),
                  ram_data_bss=ram,ram_remaining=98304-ram,fast_ram=fast,
                  local_Sloop_XIP_HAL_contract='EXACT anchors verified',
                  factory_audio_absent_in_linked_app=True)


def package(root):
    sys.path.insert(0,str(root/'scripts'))
    import stagebk9_factory_free_package as p
    out=root/'hardware/ac791n/build/stagebk9_factory_free'
    report=json.loads((out/'StageBK9_Link_Report.json').read_text())
    app=(out/'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
    check(report['result']=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
          'missing real linked ELF report')
    check(sha(app)==report['linked_app_sha256'],
          'linked app SHA altered since link')
    parent=(root/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
    fw,details=p.make(root,parent,app)
    path=out/'FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc'
    path.write_bytes(fw)
    details.update(result='PACKAGED JLFS REVIEW CANDIDATE — INDEPENDENT AUDIT REQUIRED',
                   candidate_sha256=sha(fw),
                   physical_installation_approved=False,
                   M_UPGRADE_INSTALL_NOT_EXECUTED=True,
                   sample_pool_repartitioned=False,
                   new_hotswap_or_replacement_enabled=False)
    (out/'StageBK9_Package_Report.json').write_text(json.dumps(details,indent=2)+'\n')
    print('PASS: FACTORY-FREE firmware packaged with unmodified OEM boot/CFG/VM geometry')
    print('STOP: REVIEW ONLY — DO NOT FLASH WITHOUT INDEPENDENT AUDIT:',path)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--source-only',action='store_true')
    ap.add_argument('--link',action='store_true')
    ap.add_argument('--package',action='store_true')
    ap.add_argument('--all',action='store_true')
    a=ap.parse_args();root=a.repo.resolve()
    try:
        if a.package and not(a.all or a.link):package(root)
        else:
            build(root,a.link or a.all)
            if a.all:package(root)
    except Exception as exc:
        print('STOP:',exc);raise SystemExit(1)
if __name__=='__main__':main()
