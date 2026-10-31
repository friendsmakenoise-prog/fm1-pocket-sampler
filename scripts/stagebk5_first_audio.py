#!/usr/bin/env python3
"""FM-1_806 BK5: A-only verified NOR plaintext-XIP playback trial.

Creates a LINKED and JLFS-WRAPPED REVIEW-ONLY firmware image using the
working FM805 source, exact FM793 packaging geometry and JieLi Mac toolchain.
NEVER accesses USB/MIDI/firmware updater, never programs NOR, never installs.
The firmware image is experimental and requires separate pre-flash audit.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/ac791n/build/stagebk5_first_audio'
NEW='FM-1_806'
MARK=b'STAGEBK5-FM806-XIP-A-HAL-MATCH'
SAMPLE_SHA='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
A_CRC=0xD807B786

def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,why):
    if not ok:raise RuntimeError('STOP Stage BK5: '+why)
def once(s,old,new,label):
    check(s.count(old)==1,f'{label} anchor count {s.count(old)} (required 1)')
    return s.replace(old,new,1)
def transform(s,fragment):
    """Keep all factory arrays as a failover; touch only a single router and boot init."""
    check(s.count('stagebi_provisioner_service.c')==1,'FM805 provisioner missing')
    check(s.count('#include "stagebe_bbu_flash_adapter.c"')==1,'SAVE/LOAD missing')
    check(s.count('#include "stageaz_bbx_receipt_service.c"')==1,'BBX1 missing')
    check(s.count('stagebi_usb_service()')==1,'BBX2 dispatch missing')
    check(s.count('if (boot_recovery_requested())')==1,'USB recovery missing')
    for k in 'ABC':
        check(s.count(f'BB420_SOURCE_{k}[BB_CHOP_BREAK_FRAMES]')==1,
              f'factory {k} source missing; A/B/C fallback must remain')
    check('stagebf_onecopy_runtime.c' not in s,'old one-copy study leaked')
    check('STAGEBK5-FM806-XIP-A-HAL-MATCH' not in s,'duplicate BK5 marker')
    # The declaration of ready and all flash helpers must precede the router.
    s=once(s,'static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
           '#include "stagebk5_nor_a_playback.c"\n'
           'static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
           'sample registry')
    original='return idx < ref->frames ? ref->bytes[idx] : 0xFFu;'
    replacement=('if (track==0u && bk5_a_ready && idx<BK5_A_SIZE)\n'
      '        return ((const volatile uint8_t *)(uintptr_t)FM1_XIP(BK5_A_PAYLOAD))[idx];\n'
      '    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;')
    s=once(s,original,replacement,'shared sample-code reader')
    recovery='if (boot_recovery_requested())\n        recovery_loop();'
    boot=recovery+'\n\n    /* BK5: after recovery check; before any audio DMA, LCD or normal play. */\n'
    boot+='    if (flash_ok) { fl_plain_window_init(); bk5_a_ready=bk5_a_validate_at_boot(); }'
    s=once(s,recovery,boot,'recovery / boot ordering')
    # Real boot statement, NOT a comment or an earlier mention of bb_audio_init();
    # inside the legacy 20k-line application. Restrict to the fm1_cstart body.
    entry='void fm1_cstart(void)'
    check(s.count(entry)==1,'FM805 startup entry changed/duplicated')
    startup=s.split(entry,1)[1]
    init_calls=list(re.finditer(r'(?m)^[ \t]*bb_audio_init\(\);[ \t]*$',startup))
    check(len(init_calls)==1,'expected exactly one actual audio init statement in fm1_cstart')
    validation=startup.find('bk5_a_ready=bk5_a_validate_at_boot()')
    recovery_at=startup.find('if (boot_recovery_requested())')
    check(recovery_at>=0 and validation>=0 and
          recovery_at<validation<init_calls[0].start(),
          'BK5 slot validation must happen after recovery and before actual audio init')
    check('fl_plain_window_init' in fragment and 'fl_read_ram' in fragment,
          'raw NOR/XIP dual-method boot proof missing')
    return s

def inputs(root):
    sys.path.insert(0,str(root/'scripts'))
    import stagebi_build as bi
    ref=root/'hardware/ac791n/reference/FM793_verified_image.fwsc'
    check(ref.is_file(),'FM793 authenticated reference FWSC missing')
    import stagebe_build as be
    check(sha(ref.read_bytes())==be.REF_FW_SHA,'FM793 firmware identity changed')
    s=bi.source(root)
    frag=(root/'hardware/ac791n/project/stagebk5_nor_a_playback.c').read_text()
    check(frag.count('STAGEBK5-FM806-XIP-A-HAL-MATCH')==1,'missing BK5 marker')
    return s,frag

def build(root,do_link):
    from stagebi_build import sha as oldsha
    original,frag=inputs(root)
    src=transform(original,frag)
    out=root/'hardware/ac791n/build/stagebk5_first_audio';out.mkdir(parents=True,exist_ok=True)
    source_file=out/'StageBK5_FM806_SOURCE_REVIEW_ONLY.c';source_file.write_text(src)
    report={
      'result':'SOURCE PREPARED — A-XIP EXPERIMENT — REVIEW ONLY',
      'source_parent':'FM-1_805 Stage BI factory playback / save-load / BBX2',
      'identity_planned':NEW,
      'source_sha256':sha(src.encode()),
      'source_parent_sha256':sha(original.encode()),
      'Sample_A_source':'physical NOR 0xA0400 only if raw HAL/XIP match + BBF1 header + full CRC',
      'Sample_A_pinned_CRC32':f'{A_CRC:08x}',
      'Sample_A_prepared_sha256':SAMPLE_SHA,
      'Sample_A_missing_or_invalid':'automatic original factory A fallback',
      'Sample_B_C':'original playable factory B/C unchanged',
      'flash_save_load':'FM804 Stage BE same source adapter',
      'BBX2':'FM805 original initial provisioning retained',
      'NOR_writes_from_BK5_changes':False,
      'build_host_programs_or_erases_FM1':False,
      'firmware_flash_approved':False,
      'old_companion_806_support':'NOT ESTABLISHED: FM805 identity allowlist may reject FM806',
      'flash_update_may_erase_sample_A':True,
      'requires_audited_recovery':True,
    }
    if do_link:
        actual_link(root,out,source_file,report)
        (out/'StageBK5_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
        print('PASS: FM806 real JieLi linked app (REVIEW ONLY)')
    (out/'StageBK5_Source_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: source / fallback / recovery ordering checks')
    print('REPORT:',out/'StageBK5_Source_Report.json')
    return report

def actual_link(root,out,source_file,report):
    sys.path.insert(0,str(root/'hardware/ac791n/tools'))
    import build_beta01 as base
    p=root/'hardware/ac791n/project';gen=root/'hardware/ac791n/build/beta43_src'
    hal=root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
    srcdir=root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
    deps=[hal/'fm1_flash.h',hal/'fm1_xip.h',gen/'bboy_msfa_core.c',
          root/'hardware/ac791n/beta3/app.ld',
          root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',
          p/'stagebk5_nor_a_playback.c']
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
    base.tc('cc','-c',root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S','-o',out/'crt0.o')
    for path,name in ((gen/'bboy_msfa_core.c','bboy_msfa_core'),(source_file,'bboy_beta43')):
        base.tc('cc',*flags,'-c',path,'-o',out/(name+'.o'))
    elf=out/'StageBK5_FM806_REVIEW_ONLY.elf'
    base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
            out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o','-o',elf)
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
    from stageaz_verify_audio import audio_by_name
    arrays=audio_by_name(root/'hardware/ac791n/reference/FM793_verified_source.c')
    for slot,data in arrays.items():
        check(app.count(data)==1,'factory '+slot+' missing or duplicated')
    app=bytes(app)
    file=out/'StageBK5_FM806_APP_LINK_ONLY.bin';file.write_bytes(app)
    report.update(result='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
                  linked_app_bytes=len(app),linked_app_sha256=sha(app),
                  linked_elf_sha256=sha(elf.read_bytes()),
                  app_padding_bytes=581564-len(app),app_margin_above_8K=581564-8192-len(app),
                  ram_data_bss=ram,ram_remaining=98304-ram,fast_ram=fast,
                  local_Sloop_XIP_HAL_contract='EXACT anchors verified',
                  original_factory_ABC_linked_once=True)

def package(root):
    sys.path.insert(0,str(root/'scripts'))
    import stagebe_package as pack,stagebe_build as be
    out=root/'hardware/ac791n/build/stagebk5_first_audio'
    rep=json.loads((out/'StageBK5_Link_Report.json').read_text())
    app=(out/'StageBK5_FM806_APP_LINK_ONLY.bin').read_bytes()
    check(rep.get('result')=='JIELI LINK PASS — REVIEW ONLY — NO FLASH',
          'real JieLi linker report missing')
    check(sha(app)==rep['linked_app_sha256'],'linked APP changed since review')
    # Original FM-1_793 boot, config, JLFS, OEM VM untouched. Authentic
    # A/B/C post-link factory sound carry is re-applied by this packager.
    parent=(root/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
    old_new,old_tail=pack.NEW,be.TAIL_MIN
    try:
        pack.NEW=NEW;be.TAIL_MIN=8192
        fw,detail=pack.make(parent,app)
    finally:
        pack.NEW=old_new;be.TAIL_MIN=old_tail
    check(detail['identity']==NEW,'FWSC identity wrong')
    check(detail['original_A_B_C_audio_bit_exact_once_each'],
          'factory backup banks not restored')
    path=out/'FM1_BBoy_StageBK5_FM-1_806_A_ONLY_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
    path.write_bytes(fw)
    detail.update(result='PACKAGED JLFS REVIEW CANDIDATE — INDEPENDENT REVIEW REQUIRED',
                  firmware_sha256=sha(fw),
                  original_factory_A_B_C_available_for_fallback=True,
                  active_A_only_when_boot_verified=True,
                  post_update_A_preservation_unproven=True,
                  M_UPGRADE_INSTALL_NOT_EXECUTED=True,
                  physical_flash_approved=False,
                  current_companion_FM806_compatibility_unproven=True)
    (out/'StageBK5_Package_Report.json').write_text(json.dumps(detail,indent=2)+'\n')
    print('PASS: FWSC packaged with original JLFS boot geometry — REVIEW ONLY')
    print('DO NOT FLASH UNTIL INDEPENDENT REVIEW:',path)
    print('REPORT:',out/'StageBK5_Package_Report.json')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--source-only',action='store_true')
    ap.add_argument('--link',action='store_true')
    ap.add_argument('--package',action='store_true')
    ap.add_argument('--all',action='store_true')
    a=ap.parse_args();root=a.repo.resolve()
    try:
        if a.package and not (a.all or a.link):package(root)
        else:
            build(root,a.link or a.all)
            if a.all:package(root)
    except Exception as exc:
        print('STOP:',str(exc));raise SystemExit(1)
if __name__=='__main__':main()
