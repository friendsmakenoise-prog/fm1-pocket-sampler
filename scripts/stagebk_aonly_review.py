#!/usr/bin/env python3
"""Stage BK1: fail-closed A-only NOR playback feasibility & firmware-layout audit.

NO MIDI, USB, NOR, ERASE, PROGRAM, OTA or firmware updater code. No FWSC output.
Source study keeps all three *factory* samples and explicitly forbids NOR audio.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN_A = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
PIN_SOURCE = 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
ORIGINAL = Path.home() / 'Documents/FM1 B-Boy/Prepared Samples/A.ulaw'
BI_READBACK = Path.home() / 'Documents/FM1 B-Boy/Prepared Samples/StageBI_Readback/FM805_SlotA_45ccea6483b0_NOR_readback.ulaw'
BJ_DIR = Path.home() / 'Documents/FM1 B-Boy/Prepared Samples/StageBJ_Readback'
APP_START = 0x4120
APP_END_EXCLUSIVE = 0x920DC
FILE_FLASH_END_EXCLUSIVE = 0x93000
PROJECT_START, PROJECT_END = 0x97000, 0x9B000
A_START, A_END = 0xA0000, 0xB3000
A_AUDIO_START = 0xA0400
SOURCE_ANCHOR = '''static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;
}
'''
SOURCE_STUDY = '''/* Stage BK review-only A-route injection. Factory playback on ALL slots. */
static const char stagebk_review_marker[] __attribute__((used)) =
    "STAGEBK1-A-ROUTE-FACTORY-ONLY-NOR-XIP-LOCKED";
#ifndef STAGEBK_ENABLE_UNPROVEN_NOR_AUDIO
#define STAGEBK_ENABLE_UNPROVEN_NOR_AUDIO 0
#endif
#if STAGEBK_ENABLE_UNPROVEN_NOR_AUDIO != 0
#error "STOP Stage BK: NOR XIP playback and updater persistence not hardware-verified"
#endif
static inline uint8_t stagebk_a_review_code(uint32_t idx)
{
    /* Placeholder SOURCE ONLY: NEVER read NOR from the audio ISR yet. */
    return BB420_SOURCE_A[idx];
}
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    if (idx >= ref->frames) return 0xFFu;
    if (track == 0u) return stagebk_a_review_code(idx);
    return ref->bytes[idx]; /* B/C original factory audio unchanged. */
}
'''


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def need(value: bool, msg: str):
    if not value:
        raise ValueError('STOP Stage BK1: ' + msg)


def verify_file(path: Path) -> bytes:
    need(path.is_file() and not path.is_symlink(), 'expected regular file missing: ' + str(path))
    data = path.read_bytes()
    need(len(data) == 76800, 'wrong sample byte length: ' + str(path))
    need(digest(data) == PIN_A, 'sample hash mismatch: ' + str(path))
    return data


def prepare_inputs(repo: Path, sample: Path = ORIGINAL, bi: Path = BI_READBACK, bj_dir: Path = BJ_DIR):
    a = verify_file(sample)
    need(verify_file(bi) == a, 'Stage BI readback differs')
    bj_paths = sorted(bj_dir.glob('FM805_SlotA_StageBJ_PostReboot_*.ulaw'))
    need(bool(bj_paths), 'no post-reboot Stage BJ readback found')
    bj = bj_paths[-1]
    need(verify_file(bj) == a, 'Stage BJ readback differs')
    ref = repo / 'hardware/ac791n/reference/FM793_verified_source.c'
    need(ref.is_file() and not ref.is_symlink(), 'pinned FM793 C source missing')
    need(digest(ref.read_bytes()) == PIN_SOURCE, 'FM793 source has changed')
    main = repo / 'scripts/stagebi_build.py'
    service = repo / 'hardware/ac791n/project/stagebi_provisioner_service.c'
    package = repo / 'scripts/stagebi_package.py'
    for p in (main, service, package):
        need(p.is_file() and not p.is_symlink(), 'missing approved lineage component: ' + str(p))
    src = main.read_text()
    svc = service.read_text()
    pack = package.read_text()
    need("'stagebi_provisioner_service.c'" in src and
         'stagebi_usb_service() && !bbx_receipt_service()' in src,
         'Stage BI wire integration not recognizable')
    need('BF_BASE != 0xA0000u || BF_END != 0xD9000u' in svc,
         'Stage BI flash bounds changed')
    need('stagebi_slot_virgin(frame[7])' in svc, 'virgin slot protection missing')
    need("'FM-1_805'" in pack and "pack.make(parent,app)" in pack,
         'firmware package lineage changed')
    need(APP_END_EXCLUSIVE < FILE_FLASH_END_EXCLUSIVE < PROJECT_START < PROJECT_END < A_START < A_AUDIO_START < A_END,
         'compiled layout constants overlap')
    return {'prepared_sample': str(sample), 'stage_bi_readback': str(bi),
            'stage_bj_readback': str(bj), 'sha256': PIN_A,
            'reference_sha256': PIN_SOURCE}


def optional_fwsc_audit(repo: Path):
    file = repo/'hardware/ac791n/build/stagebi_provisioner/FM1_BBoy_StageBI_FM-1_805_PROVISION_REVIEW_ONLY.fwsc'
    if not file.is_file():
        return {'file': str(file), 'status':'NOT_AVAILABLE',
                'reason':'No local review-only .fwsc; cannot inspect this packaged image'}
    sys.path.insert(0,str(repo/'scripts'))
    import stageaz_fwsc as fwsc
    _, entries = fwsc.parse(file.read_bytes(), 'FM-1_805')
    need(len(entries[0]['raw']) == FILE_FLASH_END_EXCLUSIVE,
         'UFW flash.bin unexpectedly extends beyond 0x93000')
    plain = fwsc.decrypt_flash(entries[0]['raw'])
    rows = {k: fwsc.jlfs(plain,p) for k,p in
            (('app',0x4020),('cfg',0x4040),('vm',0x4060))}
    app = rows['app']
    need(app['name']=='app.bin' and 0x4000+app['offset']==APP_START and
         0x4000+app['offset']+app['length']==APP_END_EXCLUSIVE,
         'unexpected JLFS app shape')
    need(rows['vm']['offset']==FILE_FLASH_END_EXCLUSIVE and rows['vm']['length']==0x56000,
         'OEM VM descriptor drift')
    return {'file': str(file),'status':'PASS_FILE_GEOMETRY_ONLY',
            'UFW_flash_member_exclusive_end':hex(FILE_FLASH_END_EXCLUSIVE),
            'JLFS_app_end_exclusive':hex(APP_END_EXCLUSIVE),
            'OEM_vm_descriptor':rows['vm'],
            'warning':'File geometry alone does NOT verify updater erase policy'}


def source_only_patch(src: str) -> str:
    need(src.count(SOURCE_ANCHOR)==1, 'FM793 playback router anchor missing/duplicated')
    need(src.count('static const uint8_t BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]')==1,
         'factory A fallback not present')
    for s in 'BC':
        need(src.count(f'static const uint8_t BB420_SOURCE_{s}[BB_CHOP_BREAK_FRAMES]')==1,
             'factory '+s+' fallback not present')
    out = src.replace(SOURCE_ANCHOR, SOURCE_STUDY, 1)
    need(out.count('STAGEBK1-A-ROUTE-FACTORY-ONLY-NOR-XIP-LOCKED')==1, 'A-route review marker lost')
    need(out.count('#error "STOP Stage BK: NOR XIP playback')==1, 'NOR activation lock lost')
    need(out.count('return BB420_SOURCE_A[idx];')==1, 'factory A fallback changed')
    for s in 'ABC':
        need(out.count(f'static const uint8_t BB420_SOURCE_{s}[BB_CHOP_BREAK_FRAMES]')==1,
             'factory '+s+' changed')
    return out


def run(repo: Path, source_study: bool=False, sample: Path = ORIGINAL,
        bi: Path = BI_READBACK, bj_dir: Path = BJ_DIR):
    verified=prepare_inputs(repo,sample,bi,bj_dir)
    image=optional_fwsc_audit(repo)
    sys.path.insert(0,str(repo/'scripts'))
    import stagebi_build
    compiled_src=stagebi_build.source(repo)
    patched=source_only_patch(compiled_src)
    result={'result':'REVIEW ONLY — DEVICE PLAYBACK NOT ENABLED',
      'device_sample_A_verified_sha256':PIN_A,
      'references':verified,
      'image_geometry':image,
      'sample_window':{'slot_A_start':hex(A_START),'slot_A_end_exclusive':hex(A_END),
                       'slot_A_audio':hex(A_AUDIO_START),
                       'firmware_member_end_exclusive':hex(FILE_FLASH_END_EXCLUSIVE),
                       'app_end_exclusive':hex(APP_END_EXCLUSIVE),
                       'project_storage': [hex(PROJECT_START), hex(PROJECT_END)]},
      'source_study_factory_A_fallback':True,
      'source_study_B_C_factory_untouched':True,
      'NOR_playback_enabled':False,
      'firmware_image_created':False,
      'device_firmware_flashing_approved':False,
      'blocking_proofs':['Independent updater erase/write scope for flash at 0xA0000; UFW image length is not sufficient',
         'Safe plain-NOR XIP address translation / decryption behavior at 0xA0400',
         'Real-time sample ISR latency during concurrent preview, chop voices and FX',
         'Boot-time post-update slot integrity and rollback-to-factory behavior',
         'Cross-compiled linked app RAM/flash budget and independent firmware audit']}
    print('STAGE BK1 — PLAYBACK ENGINE + FLASH OWNERSHIP REVIEW (NO DEVICE OPERATIONS)')
    print('PASS: Stage BI and post-reboot Stage BJ exactly equal prepared Sample A')
    print('PASS: pinned FM793 / FM805 lineage and A/B/C audio router anchors')
    if image['status']=='PASS_FILE_GEOMETRY_ONLY':
        print('PASS: FM805 FWSC flash.bin file ends at 0x93000, before Slot A 0xA0000')
    else:print('HOLD: local Stage BI FWSC not found; only source geometry checked')
    print('HARD STOP: updater could still erase NOR beyond its firmware file payload.')
    print('HARD STOP: flash-backed audio ISR/XIP path has not been proved on hardware.')
    if source_study:
        outdir=repo/'hardware/ac791n/build/stagebk_aonly_review'
        need(not outdir.exists() and not outdir.is_symlink(),
             'source study output already exists; refuse to overwrite')
        outdir.mkdir(parents=True)
        srcpath=outdir/'StageBK_A_Only_FactoryFallback_REVIEW_ONLY.c'
        srcpath.write_text(patched)
        result['review_source']=str(srcpath)
        result['review_source_sha256']=digest(patched.encode())
        report=outdir/'StageBK_Review_Report.json'
        report.write_text(json.dumps(result,indent=2)+'\n')
        print('GENERATED SOURCE ONLY:',srcpath)
        print('GENERATED REPORT:',report)
    print('RESULT: STAGE BK1 SOURCE / STORAGE REVIEW PASS; NO FLASH, NOR PLAYBACK STILL LOCKED.')
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--audit',action='store_true',help='Read-only checks: no files modified')
    g.add_argument('--source-study',action='store_true',help='Write an isolated C source review only, no .fwsc')
    args=ap.parse_args()
    try:
        run(ROOT, source_study=args.source_study)
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
