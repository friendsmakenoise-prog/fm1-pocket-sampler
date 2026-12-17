#!/usr/bin/env python3
"""B280: strict offline hardware-trial preflight for the existing FM855 B277.

READ-ONLY: validates previously created firmware/emulator evidence, then writes a
review-only package holding both byte-pinned images and an acceptance checklist.
Does not compile, modify firmware, access USB, approve a flash, or flash.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'hardware/ac791n/build'
sys.path.insert(0, str(ROOT / 'scripts/b278'))
B277_DEFAULT = ROOT / 'scripts/b278/B277_FM855_DUAL_CORE_DRUM_PACKAGE_REVIEW_ONLY.zip'
EVIDENCE_NAME = 'B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip'
B277_SHA = '050dced5905c327f8aa326f94625c7f2c7a3103509dd64ccfbc57dda07bb1256'
EVIDENCE_SHA = 'ea8029cc85e11897419fcd151f7aee4934c561421d8d97c8fd7035f02030fc70'
FM855_SHA = '1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e'
FM854_SHA = '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf'
APP_SHA = '8d2d792d4d3e605994a6e1ab7e0473e38da1f1b6b414dc70c3400f6e9fd95d69'
CANDIDATE = 'FM855_B277_DUAL_CORE_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
ROLLBACK = 'FM854_EXACT_ROLLBACK.fwsc'
OUTPUT = 'B280_FM855_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip'
APP_START = 0x4120
APP_BYTES = 203620
BANK_START = 0x5A000
SRAM_MIN = 3072


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def need(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError('STOP B280: ' + message)


def checked_zip(data: bytes, label: str) -> zipfile.ZipFile:
    from io import BytesIO
    archive = zipfile.ZipFile(BytesIO(data))
    names = archive.namelist()
    need(archive.testzip() is None, label + ' ZIP CRC')
    need(len(names) == len(set(names)), label + ' duplicate ZIP members')
    need(all(not name.startswith('/') and '..' not in name.split('/') for name in names),
         label + ' unsafe ZIP member names')
    need(len(names) <= 30 and sum(x.file_size for x in archive.infolist()) <= 5_000_000,
         label + ' ZIP size budget')
    return archive


def candidate_gate(package_data: bytes):
    from b278_stageaz import parse, decrypt_flash, jlfs
    archive = checked_zip(package_data, 'B277')
    need(set(archive.namelist()) == {CANDIDATE, ROLLBACK, 'receipt.json', 'README.txt'},
         'B277 exact package member allowlist')
    receipt = json.loads(archive.read('receipt.json'))
    new = archive.read(CANDIDATE)
    old = archive.read(ROLLBACK)
    need(sha(new) == FM855_SHA and sha(old) == FM854_SHA, 'candidate/rollback firmware SHA-256')
    need(receipt.get('candidate_sha256') == FM855_SHA and
         receipt.get('rollback_fm854_sha256') == FM854_SHA and
         receipt.get('identity') == 'FM-1_855', 'B277 receipt firmware identity')
    need(receipt.get('flash_approved') is False and
         receipt.get('protected_flash_preserved') is True and
         receipt.get('bank_and_cfg_preserved') is True and
         receipt.get('preflash_boot_preserved') is True and
         receipt.get('reparsed_ufw_jlfs_crc') is True, 'B277 protected-flash audit')
    need(receipt.get('auto_overlay_bytes') == 2484 and
         receipt.get('fast_filter_overlay_bytes') == 228 and
         receipt.get('revalidated_hook_count') == 9 and
         receipt.get('worker_call_verified_in_native_disassembly') is True,
         'B277 CPU1/filter relocation evidence')
    need(receipt.get('native_app_size') == APP_BYTES and
         receipt.get('static_ram_free') == 3428 and
         receipt.get('ram_reserve_minimum') == SRAM_MIN and
         receipt.get('remaining_app_to_bank_gap') == 148348,
         'B277 static memory/flash budget')
    need(receipt.get('fm854_exact_binary_base') is False and
         receipt.get('physical_timing_proven') is False and
         receipt.get('physical_audio_proven') is False and
         receipt.get('filter_persistence_implemented') is False and
         receipt.get('post_export_reset_fixed') is False,
         'B277 known-risk claims changed; require re-review')
    need(len(new) == len(old) == 699956, 'firmware outer geometry')
    logical_new, members_new = parse(new, 'FM-1_855')
    logical_old, members_old = parse(old, 'FM-1_854')
    need(len(logical_new) == len(logical_old) == 699936 and len(members_new) == len(members_old) == 8,
         'UFW member geometry')
    need(all((n['name'], n['type'], n['offset'], n['length']) ==
             (o['name'], o['type'], o['offset'], o['length']) for n, o in zip(members_new, members_old)),
         'UFW protected member layout changed')
    need(all(n['raw'] == o['raw'] for n, o in zip(members_new[1:], members_old[1:])),
         'UFW non-flash member changed')
    flash_new = decrypt_flash(members_new[0]['raw'])
    flash_old = decrypt_flash(members_old[0]['raw'])
    need(flash_new[:0x4000] == flash_old[:0x4000], 'boot/preflash changed')
    need(flash_new[0x4004:0x4020] == flash_old[0x4004:0x4020] and
         flash_new[0x4024:APP_START] == flash_old[0x4024:APP_START],
         'JLFS geometry or boot metadata altered')
    for position, label in [(0x4000, 'app_area_head'), (0x4020, 'app.bin')]:
        need(jlfs(flash_new, position)['name'] == label and
             jlfs(flash_old, position)['name'] == label,
             'protected JLFS row mismatch')
    need(flash_new[BANK_START:] == flash_old[BANK_START:], 'bank/cfg changed')
    app = flash_new[APP_START:APP_START + APP_BYTES]
    need(sha(app) == APP_SHA and app.count(b'FM-1_855') == 2 and
         b'FM-1_854' not in app, 'native app image / inner identity')
    need(APP_START + APP_BYTES < BANK_START and
         BANK_START - APP_START - APP_BYTES == 148348,
         'app / bank gap')
    need(flash_new[APP_START + APP_BYTES:BANK_START] ==
         flash_old[APP_START + APP_BYTES:BANK_START],
         'unallocated app-bank gap drift')
    return new, old


def emulator_gate(data: bytes):
    z = checked_zip(data, 'B278 R3 evidence')
    required = {'receipt.json', 'serial_4.log', 'parallel_4.log',
                'serial_16.log', 'parallel_16.log'}
    need(required.issubset(set(z.namelist())), 'B278 evidence member missing')
    r = json.loads(z.read('receipt.json'))
    need(r.get('guards_pass') is True and
         r.get('candidate_fm855_sha256') == FM855_SHA and
         r.get('flash_approved') is False and
         r.get('hardware_timing_proven') is False and
         r.get('emulator_calibrated_against_hardware') is False,
         'B278 emulator status/provenance')
    cases = r.get('cases', [])
    need(len(cases) == 4 and [c.get('name') for c in cases] ==
         ['serial_4', 'parallel_4', 'serial_16', 'parallel_16'],
         'B278 exact four-case matrix')
    summary = []
    for idx, c in enumerate(cases):
        name = c['name']
        w = c.get('words', {})
        hits = c.get('breakpoint_hits', {})
        need(c.get('case_pass') is True and c.get('returncode') == 0 and
             c.get('trace_budget_exhausted') is False and c.get('breakpoint_events', 64) < 64,
             name + ' emulator failed or trace exhausted')
        need(sha(z.read(name + '.log')) == c.get('log_sha256'),
             name + ' raw emulator log SHA-256')
        need(w.get('phase') == 5 and w.get('nonzero') == 512 and
             w.get('canary') == 1 and w.get('drum_voices') == (4 if idx < 2 else 16),
             name + ' output/voice/canary check')
        need(not hits.get('b250_audio_fault') and hits.get('bb_fm_render') == [0],
             name + ' audio-fault or foreground core mismatch')
        if idx % 2 == 0:
            need(w.get('started') == 0 and w.get('seq') == w.get('ack') == w.get('joins') == 0 and
                 not hits.get('b275_worker') and not hits.get('b251_compute'),
                 name + ' should be CPU0-only')
        else:
            need(w.get('started') == 1 and w.get('seq') == w.get('ack') == w.get('joins') == 4 and
                 hits.get('b275_worker') == [1, 1, 1, 1] and
                 hits.get('b251_compute') == [1, 1, 1, 1] and
                 hits.get('b275_snapshot') == [0, 0, 0, 0],
                 name + ' CPU1 worker/CPU0 snapshot proof')
            baseline = cases[idx - 1]['words']
            need(all(w.get(field) == baseline.get(field) for field in
                     ('audio_hash', 'voice_hash', 'drum_voice_hash', 'drum_gain_hash', 'nonzero')),
                 name + ' serial vs parallel mismatch')
        summary.append({'case': name, 'pass': True, 'voices': w['drum_voices'],
                        'cpu1_workers': len(hits.get('b275_worker', [])),
                        'audio_hash': format(w['audio_hash'], '08x'),
                        'drum_state_hash': format(w['drum_voice_hash'], '08x')})
    return summary


CHECKLIST = '''B280 FM855 HARDWARE TRIAL — REVIEW ONLY / DO NOT FLASH BEFORE APPROVAL

B277 candidate identity: FM-1_855; exact FM854 rollback accompanies it.
The candidate is a full FM846/B275 native rebuild with relocated FM851 auto-core
and FM854 resonant-filter overlays. It is NOT byte-identical to FM854.

PREFLIGHT (before owner approves any flash)
[ ] Confirm baseline FM854 boot and the exact FM854 rollback file are available.
[ ] Back up the complete musical project, samples, and FM/DX7 banks to a separate file.
[ ] Power-cycle FM854; capture a screenshot of the same busy-project benchmark.
[ ] Record FM854 CTL, OPS, MIX, TOT, LATE, FLIP, voice count and filter mode.
[ ] Test a 4-drum section, then a denser 16-drum section with identical levels.
[ ] Confirm that FM855 source rebase (not an FM854 binary patch) is acceptable.
[ ] Explicitly approve the exact FM855 firmware SHA-256 printed in receipt.json.

ONLY AFTER EXPLICIT OWNER APPROVAL AND FLASH (NOT AUTOMATED BY B280):
[ ] Boot with playback stopped; confirm FM-1_855 and normal display/buttons.
[ ] First 4-drum hits/PLAY, confirm automatic DUAL CORE activation.
[ ] Repeat 4-drum and 16-drum patterns, compare against FM854 baseline.
[ ] Run the same busy project; record CTL/OPS/MIX/TOT/LATE/FLIP and audible glitches.
[ ] Stress several simultaneous synth notes + drums, resonant filter and delay.
[ ] Stop playback before any Companion backup/restore, flash action or project export.
[ ] Save a test project, power-cycle and recall it; do not overwrite only backup.
[ ] Check filter selection after reboot; persistence is a known unfixed issue.
[ ] STOP testing and restore the exact FM854 rollback if boot, sound, stability,
    performance or project integrity regresses.

B278 R3 emulator exact output/state and CPU1 activity passed four workload cases;
there has been NO calibrated physical 1ms worker / 5ms half-buffer timing proof.
Post-export PLAY reset remains open and is NOT fixed by this firmware.
DO NOT FLASH merely because this preflight says PASS.
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=B277_DEFAULT,
                        help='pinned B277 review-only ZIP')
    parser.add_argument('--evidence', type=Path, default=None,
                        help='B278 R3 emulator evidence; auto-find root/nested B278 build or Downloads')
    parser.add_argument('--output', type=Path, default=BUILD / OUTPUT)
    args = parser.parse_args()
    evidence = args.evidence
    if evidence is None:
        # B278 writes the evidence inside a unique B278_FM855_EMU_* folder.
        # Prefer an exact SHA-pinned R3 result over older STOP evidence.
        options = [BUILD / EVIDENCE_NAME, Path.home() / 'Downloads' / EVIDENCE_NAME]
        options += sorted(BUILD.glob('B278_FM855_EMU_*/' + EVIDENCE_NAME))
        matching = [p for p in options if p.is_file() and not p.is_symlink()
                    and sha(p.read_bytes()) == EVIDENCE_SHA]
        evidence = matching[0] if matching else next(
            (p for p in options if p.is_file() and not p.is_symlink()), options[0])
    report = {'status': 'STOP B280: preflight incomplete', 'flash_approved': False,
              'device_access': False, 'firmware_generated': False,
              'physical_audio_proven': False, 'physical_timing_proven': False,
              'trial_ready_for_owner_review': False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    images = None
    try:
        need(args.package.is_file(), 'missing B277 fixture: ' + str(args.package))
        need(evidence.is_file(), 'missing B278 R3 emulator evidence: ' + str(evidence))
        package_bytes = args.package.read_bytes()
        evidence_bytes = evidence.read_bytes()
        need(sha(package_bytes) == B277_SHA, 'B277 package SHA-256')
        need(sha(evidence_bytes) == EVIDENCE_SHA, 'B278 R3 evidence SHA-256')
        images = candidate_gate(package_bytes)
        cases = emulator_gate(evidence_bytes)
        report.update(status='PASS B280 OFFLINE IMAGE + EMULATOR PREFLIGHT — REVIEW ONLY',
                      trial_ready_for_owner_review=True, firmware_identity='FM-1_855',
                      candidate_sha256=FM855_SHA, rollback_sha256=FM854_SHA,
                      b277_package_sha256=B277_SHA, emulator_evidence_sha256=EVIDENCE_SHA,
                      emulated_scenarios=cases, static_sram_free_bytes=3428,
                      minimum_static_sram_reserve_bytes=SRAM_MIN,
                      app_bank_gap_bytes=148348, exact_fm854_binary_base=False,
                      source_rebuild_fm846=True, filter_persistence_fixed=False,
                      post_export_play_reset_fixed=False, timing_limits_provisional=True)
    except Exception as exc:
        report['status'] = str(exc)
        images = None
    with zipfile.ZipFile(args.output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('receipt.json', json.dumps(report, indent=2) + '\n')
        archive.writestr('TRIAL_CHECKLIST.txt', CHECKLIST)
        if images is not None:
            archive.writestr('firmware/' + CANDIDATE, images[0])
            archive.writestr('firmware/' + ROLLBACK, images[1])
    print(report['status'])
    print('REVIEW ZIP:', args.output)
    print('NO FLASH APPROVAL; NO DEVICE CONTACT; NO NEW FIRMWARE COMPILED')
    return 0 if images is not None else 1


if __name__ == '__main__':
    sys.exit(main())
