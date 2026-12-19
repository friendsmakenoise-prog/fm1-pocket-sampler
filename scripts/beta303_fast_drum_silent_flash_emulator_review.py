#!/usr/bin/env python3
"""B303: exact B301 fast drum native app, 32 silent renders/flash-quiet emulator.

This reuses the *already accepted* B292 emulator-only source and parser, with
B302's exact independently accepted native image, updated PC aliases and
the original B301 B265 flash-quiet overlay address. No firmware or device.
"""
from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta302_fast_drum_integrated_emulator_review as b302
import beta292_integrated_silent_flash_emulator_review as b292
import beta286_fm855_diagnostic_emulator_review as harness
from beta278_fm855_core_drum_emulator import sy

BUILD=ROOT/'hardware/ac791n/build'
B302_NAME='B302_FAST_DRUM_INTEGRATED_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
B302_SHA='496822172a537d4aaad1c86f20183b5f813b0d26469419f1660806c12d0fa513'
B303_OUTPUT='B303_FAST_DRUM_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'
PASSES=b292.PASSES
TRACE=b292.TRACE
ORIGINAL_GENERATOR=b292.ORIGINAL_RETRIGGER_SOURCE
EXPECTED_B302_CASES=tuple(harness.CASES)

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError('STOP B303: '+msg)

def locate_b302()->Path:
    candidates=[BUILD/B302_NAME,Path.home()/'Downloads'/B302_NAME]
    candidates.extend(sorted(BUILD.glob('B286_FM855_DIAG_EMU_*/'+B302_NAME)))
    for p in dict.fromkeys(candidates):
        if p.is_file() and not p.is_symlink() and p.stat().st_size<5_000_000 and sha(p.read_bytes())==B302_SHA:
            return p
    raise ValueError('STOP B303: successful exact B302 owner evidence ZIP missing')

def validate_b302()->dict:
    with zipfile.ZipFile(locate_b302()) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             not any(n.startswith('/') or '..' in n.split('/') for n in names),
             'owner B302 ZIP integrity/safe members')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt.get('status','').startswith('PASS B302 9/9') and
             receipt.get('guards_pass') is True and
             receipt.get('emulator_cases_passed')==9 and
             receipt.get('b301_integrated_app_sha256')==b302.APP_SHA and
             receipt.get('b301_owner_zip_sha256')==b302.SOURCE_SHA and
             receipt.get('flash_approved') is False and
             receipt.get('firmware_generated') is False and
             receipt.get('device_access') is False,
             'B302 owner nine-case accepted result changed')
        cases=receipt.get('cases',[])
        need(len(cases)==9 and
             {c['name'] for c in cases}=={name for _,name in EXPECTED_B302_CASES},
             'B302 cases incomplete/duplicate')
        need(all(c.get('case_pass') is True and c.get('returncode')==0 and
                 c.get('trace_budget_exhausted') is False and
                 sha(z.read(c['name']+'.log'))==c.get('log_sha256')
                 for c in cases),
             'B302 raw nine-case log hash/evidence changed')
        return receipt

def fixture():
    validate_b302()
    image,headers,aliases,pcs=b302.native_fixture()
    with zipfile.ZipFile(b302.locate()) as z:
        sytext=z.read('auto_overlay_symbols.txt').decode()
        pc=sy(sytext,'b265_flash_quiet')
        need(b302.APP+b302.PARENT_BYTES<=pc<
             b302.APP+b302.APP_BYTES,
             'B301 flash-quiet symbol not in appended native auto overlay')
        need('b265_flash_quiet' in
             z.read('auto_overlay_disassembly.txt').decode(),
             'real B301 native B265 flash guard routine absent')
        need('b265_flash_quiet' not in aliases,
             'stale emulator flash-quiet alias')
        aliases['b265_flash_quiet']=pc
        pcs['b265_flash_quiet']=pc
    return image,headers,aliases,pcs

def source()->bytes:
    need(harness.retrigger_source in (ORIGINAL_GENERATOR,source),
         'emulator generator unexpectedly replaced')
    return b292.source()

def main():
    # Harness mutates global hooks; only one invocation per Python process.
    need(harness.retrigger_source is ORIGINAL_GENERATOR,
         'shared B286 generator already patched; avoid recursive source')
    _,_,_,pcs=fixture()
    need('b265_flash_quiet' in pcs,'missing original native flash guard')
    hook=int(b302.RESULTS['boot_hook'],16)
    harness.input_fixture=fixture
    harness.retrigger_source=source
    harness.parse=b292.parse
    harness.CASES=PASSES
    harness.TRACE=TRACE
    harness.B285_APP_SHA=b302.APP_SHA
    harness.HOOK=hook
    harness.OUTNAME=B303_OUTPUT
    harness.PASS_STATUS=(
       'PASS B303 3/3 B301 FAST DRUM SILENT/FLASH QUIET '
       'CPU1 LIFECYCLE EMULATOR - REVIEW ONLY')
    harness.REPORT_INPUTS={
        'b301_integrated_app_sha256':b302.APP_SHA,
        'b301_native_zip_sha256':b302.SOURCE_SHA,
        'b302_pass_evidence_sha256':B302_SHA,
        'b301_actual_boot_hook':hex(hook),
        'b301_flash_quiet_pc':hex(pcs['b265_flash_quiet']),
        'bounded_render_blocks':32,
        'expected_jobs_per_cpu1_case':128,
        'normal_core_activation_tested':False,
        'onboard_flash_erase_write_tested':False,
        'sustained_real_time_idle_tested':False,
        'physical_deadline_proven':False,
        'SAVE_to_PLAY_reset_fixed':False,
        'device_access':False,'firmware_generated':False,'flash_approved':False,
    }
    return harness.run()

if __name__=='__main__':
    raise SystemExit(main())
