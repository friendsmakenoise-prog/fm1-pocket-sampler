#!/usr/bin/env python3
"""FM-1_807 BK8: A/B/C verified NOR plaintext-XIP playback trial.

Creates a LINKED and JLFS-WRAPPED REVIEW-ONLY firmware image using the
working FM805 source, exact FM793 packaging geometry and JieLi Mac toolchain.
NEVER accesses USB/MIDI/firmware updater, never programs NOR, never installs.
The firmware image is experimental and requires separate pre-flash audit.
"""
from __future__ import annotations
import argparse,hashlib,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/ac791n/build/stagebk8_abc_first_audio'
NEW='FM-1_807'
MARK=b'STAGEBK8-FM807-XIP-ABC-HAL-MATCH'
SAMPLE_SHA='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
A_CRC=0xD807B786

def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,why):
    if not ok:raise RuntimeError('STOP Stage BK8: '+why)
def once(s,old,new,label):
    check(s.count(old)==1,f'{label} anchor count {s.count(old)} (required 1)')
    return s.replace(old,new,1)
def transform(s,fragment):
    """Retain all factory fallback and Stage BI services; change single sample route."""
    check(s.count('stagebi_provisioner_service.c')==1,'FM805 provisioner missing')
    check(s.count('#include "stagebe_bbu_flash_adapter.c"')==1,'SAVE/LOAD missing')
    check(s.count('#include "stageaz_bbx_receipt_service.c"')==1,'BBX1 missing')
    check(s.count('stagebi_usb_service()')==1,'BBX2 dispatch missing')
    check(s.count('if (boot_recovery_requested())')==1,'USB recovery missing')
    for k in 'ABC':
        check(s.count(f'BB420_SOURCE_{k}[BB_CHOP_BREAK_FRAMES]')==1,
              f'factory {k} source missing or duplicated')
    check('stagebf_onecopy_runtime.c' not in s,'old one-copy study leaked')
    check('STAGEBK8-FM807-XIP-ABC-HAL-MATCH' not in s,'duplicate BK8 marker')
    s=once(s,'static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
           '#include "stagebk8_nor_abc_playback.c"\n'
           'static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {',
           'sample registry')
    original='return idx < ref->frames ? ref->bytes[idx] : 0xFFu;'
    replacement=('if (track < BK8_N_SLOTS && bk8_slot_ready[track] && idx < BK8_SIZE)\n'
      '        return ((const volatile uint8_t *)(uintptr_t)FM1_XIP('
      'BK8_BASE + track*BK8_STRIDE + BK8_HEADER))[idx];\n'
      '    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;')
    s=once(s,original,replacement,'single ABC sample-code reader')
    recovery='if (boot_recovery_requested())\n        recovery_loop();'
    boot=recovery+'\n\n    /* BK8: XIP sanity/CRC for A/B/C before audio DMA starts. */\n'
    boot+='    if (flash_ok) { fl_plain_window_init(); bk8_check_slots_before_audio(); }'
    s=once(s,recovery,boot,'recovery / boot ordering')
    entry='void fm1_cstart(void)'
    check(s.count(entry)==1,'FM805 startup entry changed/duplicated')
    startup=s.split(entry,1)[1]
    init_calls=list(re.finditer(r'(?m)^[ \t]*bb_audio_init\(\);[ \t]*$',startup))
    check(len(init_calls)==1,'expected exactly one actual audio init statement in fm1_cstart')
    validation=startup.find('bk8_check_slots_before_audio()')
    recovery_at=startup.find('if (boot_recovery_requested())')
    check(recovery_at>=0 and validation>=0 and recovery_at<validation<init_calls[0].start(),
          'BK8 validation must happen after recovery and before actual audio init')
    for anchor in ('fl_read_ram','bk8_raw_xip_match',
                   'bk8_crc32_xip','bk8_validate_at_boot','bk8_slot_ready'):
        check(anchor in fragment,'missing BK8 raw NOR/XIP/CRC contract '+anchor)
    return s

def inputs(root):
    sys.path.insert(0,str(root/'scripts'))
    import stagebi_build as bi
    ref=root/'hardware/ac791n/reference/FM793_verified_image.fwsc'
    check(ref.is_file(),'FM793 authenticated reference FWSC missing')
    import stagebe_build as be
    check(sha(ref.read_bytes())==be.REF_FW_SHA,'FM793 firmware identity changed')
    s=bi.source(root)
    frag=(root/'hardware/ac791n/project/stagebk8_nor_abc_playback.c').read_text()
    check(frag.count('STAGEBK8-FM807-XIP-ABC-HAL-MATCH')==1,'missing BK8 marker')
    # Assert the FM805 parent still generates the independently audited and
    # physically heard FM806 source. No silent lineage change is allowed.
    import stagebk5_first_audio as bk5
    legacy=(root/'hardware/ac791n/project/stagebk5_nor_a_playback.c').read_text()
    source_806=bk5.transform(s,legacy)
    check(sha(source_806.encode())=='692e47c92e1d4e665b04e134c4dda641810722e7e722b3cc3ca098fb378ee496',
          'FM806 known-working A playback parent source changed')
    report_806=root/'hardware/ac791n/build/stagebk5_first_audio/StageBK5_Source_Report.json'
    check(report_806.is_file(),'known working FM806 source report missing')
    previous=json.loads(report_806.read_text())
    check(previous.get('source_sha256')==sha(source_806.encode()),
          'local FM806 source report differs from audited and heard firmware lineage')
    fw806=root/'hardware/ac791n/build/stagebk5_first_audio/FM1_BBoy_StageBK5_FM-1_806_A_ONLY_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
    check(fw806.is_file() and sha(fw806.read_bytes())=='a30f4dd1fe02ff52904797ffa88f1842215e38fd475535689d17ab8c72ccf7a6',
          'known-working FM806 firmware reference missing/modified')
    return s,frag

def build(root,do_link):
    original,frag=inputs(root)
    src=transform(original,frag)
    out=root/'hardware/ac791n/build/stagebk8_abc_first_audio';out.mkdir(parents=True,exist_ok=True)
    source_file=out/'StageBK8_FM807_SOURCE_REVIEW_ONLY.c';source_file.write_text(src)
    report={
      'result':'SOURCE PREPARED — ABC-XIP EXPERIMENT — REVIEW ONLY',
      'source_parent':'FM-1_805 Stage BI factory playback / save-load / BBX2',
      'identity_planned':NEW,
      'source_sha256':sha(src.encode()),
      'source_parent_sha256':sha(original.encode()),
      'Sample_A_source':'known working A NOR router retained; pinned CRC, raw HAL/XIP and full CRC',
      'Sample_A_pinned_CRC32':f'{A_CRC:08x}',
      'Sample_A_prepared_sha256':SAMPLE_SHA,
      'Sample_A_missing_or_invalid':'automatic original factory A fallback',
      'Sample_B_C':'custom B/C NOR if raw HAL/XIP/header/full CRC pass; individual factory fallbacks',
      'B_C_crc_policy':'committed BBF1 header CRC32, not hard-coded demo bytes',
      'physical_slot_b':'0xB3000..0xC5FFF; payload at 0xB3400',
      'physical_slot_c':'0xC6000..0xD8FFF; payload at 0xC6400',
      'flash_save_load':'FM804 Stage BE same source adapter',
      'BBX2':'FM805 original initial provisioning retained',
      'NOR_writes_from_BK8_changes':False,
      'build_host_programs_or_erases_FM1':False,
      'firmware_flash_approved':False,
      'old_companion_807_support':'NOT ESTABLISHED: FM805/806 identity allowlist may reject FM807',
      'flash_update_may_erase_sample_A_B_C':True,
      'requires_audited_recovery':True,
    }
    if do_link:
        actual_link(root,out,source_file,report)
        (out/'StageBK8_Link_Report.json').write_text(json.dumps(report,indent=2)+'\n')
        print('PASS: FM807 real JieLi linked app (REVIEW ONLY)')
    (out/'StageBK8_Source_Report.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: ABC source / factory fallback / recovery ordering checks')
    print('REPORT:',out/'StageBK8_Source_Report.json')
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
          p/'stagebk8_nor_abc_playback.c']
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
    elf=out/'StageBK8_FM807_REVIEW_ONLY.elf'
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
    file=out/'StageBK8_FM807_APP_LINK_ONLY.bin';file.write_bytes(app)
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
    out=root/'hardware/ac791n/build/stagebk8_abc_first_audio'
    rep=json.loads((out/'StageBK8_Link_Report.json').read_text())
    app=(out/'StageBK8_FM807_APP_LINK_ONLY.bin').read_bytes()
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
    path=out/'FM1_BBoy_StageBK8_FM-1_807_ABC_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
    path.write_bytes(fw)
    detail.update(result='PACKAGED JLFS REVIEW CANDIDATE — INDEPENDENT REVIEW REQUIRED',
                  firmware_sha256=sha(fw),
                  original_factory_A_B_C_available_for_fallback=True,
                  active_NOR_A_B_C_only_when_boot_verified=True,
                  post_update_A_B_C_preservation_unproven=True,
                  M_UPGRADE_INSTALL_NOT_EXECUTED=True,
                  physical_flash_approved=False,
                  current_companion_FM807_compatibility_unproven=True)
    (out/'StageBK8_Package_Report.json').write_text(json.dumps(detail,indent=2)+'\n')
    print('PASS: FWSC packaged with original JLFS boot geometry — REVIEW ONLY')
    print('DO NOT FLASH UNTIL INDEPENDENT REVIEW:',path)
    print('REPORT:',out/'StageBK8_Package_Report.json')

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
