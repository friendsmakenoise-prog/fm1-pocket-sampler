#!/usr/bin/env python3
"""Stage BK2: *link-only* FM805 lineage-preserving Slot A route feasibility.

Creates source/ELF/APP-BIN reports for OFFLINE REVIEW ONLY. No .fwsc image is
created; no USB, MIDI, update, flash, NOR write or device operation is supported.
The A path deliberately returns the factory recording. Do not flash.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_SHA = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
REF_SHA = 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
BK1_C_SHA = '3132392e5352514a028a9beda9fce9075277d62d585dd9cab81fdefdc03d2e9d'
MARK = 'STAGEBK2-A-ROUTE-FM805-LINK-REVIEW-ONLY'
MARK_BYTES = MARK.encode('ascii')
BI_MARK = b'STAGEBI805-PROVISION-FIRST-ONLY-ABC-FACTORY-PLAYBACK-RETAINED'
APP_MAX = 581564 - 8192
SIZE = 76800


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def guard(ok: bool, msg: str) -> None:
    if not ok:
        raise RuntimeError('STOP Stage BK2: ' + msg)


def write_new_or_identical(path: Path, value: bytes) -> None:
    """Reject any conflicting output rather than clobbering someone else's work."""
    if path.exists():
        guard(path.is_file() and path.read_bytes() == value,
              'refusing to overwrite changed review artifact: ' + str(path))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as fh:
        fh.write(value)


def check_references(root: Path) -> dict:
    ref = root/'hardware/ac791n/reference/FM793_verified_source.c'
    guard(ref.is_file() and digest(ref.read_bytes()) == REF_SHA, 'FM793 source hash/lineage changed')
    report_path = root/'hardware/ac791n/build/stagebk_aonly_review/StageBK_Review_Report.json'
    guard(report_path.is_file(), 'missing prior BK1 report; run BK1 first')
    report = json.loads(report_path.read_text())
    guard(report.get('result') == 'REVIEW ONLY — DEVICE PLAYBACK NOT ENABLED',
          'BK1 audit result changed')
    guard(report.get('NOR_playback_enabled') is False and report.get('device_firmware_flashing_approved') is False,
          'BK1 unapproved device mode')
    guard(report.get('device_sample_A_verified_sha256') == SAMPLE_SHA, 'BK1 sample digest changed')
    guard(report.get('review_source_sha256') == BK1_C_SHA, 'unexpected BK1 C source digest')
    bk1 = Path(report['review_source'])
    guard(bk1.is_file() and digest(bk1.read_bytes()) == BK1_C_SHA,
          'BK1 generated source absent or modified')
    refs = report.get('references', {})
    for key in ('prepared_sample', 'stage_bi_readback', 'stage_bj_readback'):
        path = Path(refs.get(key, ''))
        guard(path.is_file(), 'missing ' + key)
        data = path.read_bytes()
        guard(len(data) == SIZE and digest(data) == SAMPLE_SHA,
              'changed/mismatching ' + key)
    geom = report.get('image_geometry', {})
    guard(geom.get('status') == 'PASS_FILE_GEOMETRY_ONLY'
          and geom.get('UFW_flash_member_exclusive_end') == '0x93000',
          'prior firmware image geometry not established')
    return {'samples': 'BK1 + Stage BI + Stage BJ verified, three exact equal bytes',
            'slot_a_sha256': SAMPLE_SHA,
            'bk1_source_sha256': BK1_C_SHA,
            'image_file_end': '0x93000',
            'updater_erase_preservation': 'UNPROVEN — HARD STOP'}


def transform(source: str) -> str:
    """Integrate into the *Stage BI FM805* playback router, retaining all features."""
    guard(source.count('#include "stagebi_provisioner_service.c"') == 1,
          'must start from the FM805 Stage BI provisioning source')
    guard(source.count('if (!stagebi_usb_service() && !bbx_receipt_service()) {') == 1,
          'FM805 USB dispatcher missing/changed')
    for token in ('#include "stagebe_bbu_flash_adapter.c"',
                  '#include "stagebe_project_journal.c"',
                  'if (boot_recovery_requested())',
                  'flash_ok = FL_FAR(fl_jedec_ram)() == 0x856014u;'):
        guard(source.count(token) == 1, 'working FM805 anchor missing: ' + token)
    for slot in 'ABC':
        guard(source.count(f'BB420_SOURCE_{slot}[BB_CHOP_BREAK_FRAMES]') == 1,
              'factory '+slot+' array absent/duplicated')
    old = '''static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;
}'''
    guard(source.count(old) == 1, 'pinned playback router must occur exactly once')
    guard(MARK not in source and 'STAGEBK_ENABLE_' not in source and 'stagebk_a_review_code' not in source,
          'earlier BK route already applied')
    replacement = '''/* Stage BK2 / FM805: linked-route feasibility ONLY.
 * Slot A continues to use the original factory bytes in every audio path.
 * NEVER enable NOR XIP here: updater scope, address mapping and ISR latency
 * are not independently proven, and A must be protected until they are.
 */
static const char stagebk2_marker[] __attribute__((used)) =
    "STAGEBK2-A-ROUTE-FM805-LINK-REVIEW-ONLY";
#define STAGEBK2_NOR_AUDIO_APPROVED 0
#if STAGEBK2_NOR_AUDIO_APPROVED != 0
#error "STOP BK2: NOR A playback cannot be enabled by build flags"
#endif
_Static_assert(BB_CHOP_BREAK_FRAMES == 76800u, "pinned Slot A sample frame count");
static inline uint8_t stagebk2_a_factory_code(uint32_t idx)
{
    return BB420_SOURCE_A[idx]; /* NOR A never dereferenced in BK2 */
}
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    if (idx >= ref->frames) return 0xFFu;
    return track == 0u ? stagebk2_a_factory_code(idx) : ref->bytes[idx];
}'''
    result = source.replace(old, replacement, 1)
    guard(result.count('bbah_phrase_code(uint32_t track, uint32_t idx)') == 1,
          'routing duplicate')
    for token in ('#include "stagebi_provisioner_service.c"',
                  '#include "stagebe_project_journal.c"',
                  'if (!stagebi_usb_service() && !bbx_receipt_service()) {',
                  'if (boot_recovery_requested())'):
        guard(result.count(token) == 1, 'critical lineage changed after route modification')
    for slot in 'ABC':
        guard(result.count(f'BB420_SOURCE_{slot}[BB_CHOP_BREAK_FRAMES]') == 1,
              'factory sound missing after transform: ' + slot)
    guard('FM1_XIP(0xA0400' not in result and 'stagebf_scan_boot_slots' not in result,
          'unproven direct-XIP audio introduced')
    return result


def compose(root: Path):
    sys.path.insert(0, str(root/'scripts'))
    import stagebi_build
    original = stagebi_build.source(root)
    guard(original.count('bbah_phrase_code(uint32_t track, uint32_t idx)') == 1,
          'FM805 source routing has drifted')
    return original, transform(original)


def output(root: Path) -> Path:
    return root/'hardware/ac791n/build/stagebk2_link_review'


def source_only(root: Path) -> dict:
    evidence = check_references(root)
    parent, src = compose(root)
    out = output(root)
    c = out/'StageBK2_FM805_A_ONLY_LINK_REVIEW_ONLY.c'
    write_new_or_identical(c, src.encode())
    report = {
        'result': 'FM805 SOURCE COMPOSED — REVIEW ONLY — NO FLASH',
        'sample_evidence': evidence,
        'parent': 'FM-1_805 Stage BI complete factory-playback provisioning source',
        'parent_source_sha256': digest(parent.encode()),
        'source_sha256': digest(src.encode()),
        'source_path': str(c),
        'a_playback': 'FACTORY — with A-only routing seam',
        'b_c_playback': 'ORIGINAL FACTORY UNCHANGED',
        'save_load': 'Stage BE services retained',
        'usb': 'BBX1 + Stage BI BBX2 services retained',
        'nor_a_xip_playback': False,
        'flashable_firmware_created': False,
        'hardware_installation_approved': False,
        'blocking_proofs': [
            'Updater erase/write behaviour beyond 0x93000; preservation of committed NOR Slot A',
            'Plain-NOR XIP mapping and correctness versus Stage BJ HAL readback',
            'Audio ISR latency with chopping, preview and FX under load',
            'Actual successful cross-link plus independent binary/flash scope audit',
            'Recovery/rollback plan after any firmware updater trial',
        ],
    }
    write_new_or_identical(out/'StageBK2_Source_Report.json',
                           (json.dumps(report,indent=2)+'\n').encode())
    print('PASS: pinned Stage BI FM805 + Stage BE SAVE/LOAD + BBX2 provenance')
    print('PASS: A-only factory fallback seam, B/C unchanged; no NOR reads in audio ISR')
    print('SOURCE:', c)
    print('REPORT:', out/'StageBK2_Source_Report.json')
    return report


def linked(root: Path) -> dict:
    report = source_only(root)
    out = output(root)
    prj = root/'hardware/ac791n/project'
    gen = root/'hardware/ac791n/build/beta43_src'
    hal = root/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
    srcdir = root/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
    needed = [gen/'bboy_msfa_core.c',
              root/'hardware/ac791n/beta3/app.ld',
              root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',
              prj/'stagebi_provisioner_service.c', prj/'stagebf_onecopy.c',
              prj/'stagebg_wire.c', prj/'stagebe_project_journal.c',
              prj/'stagebe_bbu_flash_adapter.c']
    for p in needed:
        guard(p.is_file(), 'missing JieLi link dependency: ' + str(p))
    sys.path.insert(0, str(root/'hardware/ac791n/tools'))
    import build_beta01 as base
    flags = ['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function',
             '-I'+str(hal.relative_to(root)), '-I'+str(srcdir.relative_to(root)),
             '-I'+str(gen.relative_to(root)), '-I'+str(prj.relative_to(root)),
             '-I'+str(out.relative_to(root))]
    base.tc('cc','-c',root/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S',
            '-o',out/'crt0.o')
    for file,name in ((gen/'bboy_msfa_core.c','bboy_msfa_core'),
                      (Path(report['source_path']),'bboy_beta43')):
        base.tc('cc',*flags,'-c',file,'-o',out/(name+'.o'))
    elf = out/'StageBK2_FM805_LINK_ONLY_DO_NOT_FLASH.elf'
    base.tc('pi32v2/bin/ld','--gc-sections','-T',root/'hardware/ac791n/beta3/app.ld',
            out/'crt0.o',out/'bboy_beta43.o',out/'bboy_msfa_core.o','-o',elf)
    syms = base.tc('common/bin/objdump','-t',elf)
    result=bytearray()
    for section,label in (('text',None),('ram_text','_rt_load'),('data','_data_load')):
        path=out/(section+'.bin')
        base.tc('common/bin/objcopy','-O','binary','-j','.'+section,elf,path)
        chunk=path.read_bytes()
        if label and chunk:
            gap=base.symval(syms,label)-base.APP_XIP-len(result)
            guard(gap>=0,'link sections physically overlap: '+section)
            result.extend(b'\xff'*gap)
        result.extend(chunk)
    result.extend(b'\xff'*(-len(result)%4))
    ram=base.symval(syms,'_bss_end')-base.RAM_ORIGIN
    fast=base.symval(syms,'_rt_end')-base.symval(syms,'_rt_start')
    guard(result[:4]==bytes.fromhex('04818000'),'entry stub changed')
    guard(len(result)<=APP_MAX, 'insufficient app tail reserve, bytes: '+str(len(result)))
    guard(ram<=98304 and fast<=24576, 'RAM/fast RAM budget')
    guard(result.count(BI_MARK)==1, 'Stage BI firmware marker not linked')
    guard(result.count(MARK_BYTES)==1, 'Stage BK2 link marker not linked exactly once')
    guard(result.count(b'STAGEAZ803-ABC-REHEARSAL')==1,'BBX1 factory service missing')
    guard(result.count(b'STAGEBE804-PROJECT0_1-SAVE-97000-9B000')==1,'SAVE marker missing')
    guard(result.count(b'FM-1_994')==2,'FM805 compiler identities changed')
    sys.path.insert(0,str(root/'scripts'))
    from stageaz_verify_audio import audio_by_name
    sounds=audio_by_name(root/'hardware/ac791n/reference/FM793_verified_source.c')
    for slot, data in sounds.items():
        guard(result.count(data)==1, 'factory '+slot+' audio missing or duplicated in linked app')
    app=out/'StageBK2_FM805_LINK_ONLY_DO_NOT_FLASH_APP.bin'
    write_new_or_identical(app,bytes(result))
    report.update(result='JIELI LINK SUCCESS — REVIEW ONLY — NO FLASH',
                  link_app_bytes=len(result), app_max=APP_MAX,
                  unallocated_app_tail=581564-len(result),
                  ram_data_bss=ram,fast_ram=fast,
                  elf_sha256=digest(elf.read_bytes()),linked_app_sha256=digest(result),
                  linked_app=str(app),
                  original_factory_A_B_C_each_bit_exact_once=True)
    write_new_or_identical(out/'StageBK2_Link_Report.json',
                           (json.dumps(report,indent=2)+'\n').encode())
    print('PASS: JieLi ELF linkage, factory ABC verified, RAM/flash budgets checked')
    print('APP BYTES:',len(result),'UNALLOCATED TAIL:',581564-len(result))
    print('LINK REPORT:',out/'StageBK2_Link_Report.json')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--source-only',action='store_true')
    mode.add_argument('--link-review',action='store_true')
    args=parser.parse_args()
    root=ROOT
    if args.audit:
        print('STAGE BK2 — FM805 LINEAGE / NOR PLAYBACK SAFETY AUDIT (NO DEVICE)')
        check_references(root)
        compose(root)
        print('PASS: Stage BJ sample provenance and current Stage BI source')
        print('HARD STOP: physical updater preservation / XIP / ISR not yet proven')
    elif args.source_only:
        source_only(root)
    else:
        linked(root)
    print('NOR PLAYBACK: DISABLED | FIRMWARE IMAGE: NONE | DEVICE ACTIONS: NONE')


if __name__=='__main__':
    try:
        main()
    except (ValueError,RuntimeError,FileNotFoundError,ImportError) as error:
        print('STOP:',error,file=sys.stderr)
        raise SystemExit(2)
