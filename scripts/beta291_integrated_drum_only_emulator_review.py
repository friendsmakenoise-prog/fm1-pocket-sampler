#!/usr/bin/env python3
"""B291 full B290 FM855-behaviour image in the actual 2-core emulator.

Replays the already B289-PASS nine-case harness on the exact B290 integrated
native program: CPU0 six FM voices+Bass, CPU1 16 drums, automatic core and
fast resonant filter. This is *not* an emulator of the real SAVE/idle/PLAY
sequence, native wall-clock deadlines, or a flashable firmware.
"""
from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta289_cpu0_fm_cpu1_drum_emulator_review as b289
from beta276_fm854_drum_rebase_review import elf_sections, op_call

BUILD=ROOT/'hardware/ac791n/build'
B290_NAME='B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip'
B290_SHA='e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd'
B290_APP_SHA='3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304'
PARENT_SHA=b289.NATIVE_APP_SHA
APP=b289.APP
BASE=b289.BASE
HOOK=b289.BOOT_HOOK
B290_LEN=185148
OUTNAME='B291_INTEGRATED_DRUM_ONLY_EMULATOR_EVIDENCE_REVIEW_ONLY.zip'

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(cond,why):
    if not cond:raise ValueError('STOP B291: '+why)

def locate():
    candidates=[BUILD/B290_NAME,Path.home()/'Downloads'/B290_NAME]
    candidates.extend(sorted(BUILD.glob('B290_DRUM_NATIVE_REBASE_*/'+B290_NAME)))
    good=[p for p in dict.fromkeys(candidates)
          if p.is_file() and not p.is_symlink()
          and 0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==B290_SHA]
    need(bool(good),'exact uploaded B290 native ZIP is missing or SHA does not match')
    return good[0]

def fixture():
    # B289 re-verifies every B288 ELF and native symbol pin before we inject
    # any test-only code. No symbol addresses are assumed from B290 overlays.
    image,headers,aliases,pcs=b289.input_fixture()
    path=locate()
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)),
             'B290 source ZIP CRC or duplicate entries')
        need(not any(n.startswith('/') or '..' in n.split('/') for n in names),
             'unsafe source ZIP entry')
        r=json.loads(z.read('receipt.json'))
        need(r.get('guards_pass') is True and
             r.get('firmware_generated') is False and
             r.get('flash_approved') is False and
             r.get('auto_overlay_rebased') is True and
             r.get('resonant_fast_overlay_rebased') is True and
             r.get('all_nine_calls_exclusively_patched') is True and
             r.get('static_ram_free')==5876 and
             r.get('remaining_app_to_bank_gap')==166820 and
             r.get('b288_elf_sha256')==b289.NATIVE_ELF_SHA and
             r.get('b288_zip_sha256')==b289.NATIVE_ZIP_SHA,
             'B290 receipt is not the reviewed native application')
        base=z.read('B288_parent_app_load.bin')
        app=z.read('B290_REBASED_APP_BINARY_REVIEW_ONLY_DO_NOT_FLASH.bin')
        need(sha(base)==PARENT_SHA and len(base)==182232,
             'B290 parent diverged from verified B288 ELF load bytes')
        need(sha(app)==B290_APP_SHA==r.get('rebased_app_sha256')
             and len(app)==B290_LEN==r.get('rebased_app_bytes'),
             'B290 integrated app SHA or size changed')
        need(bytes(image[APP-BASE:APP-BASE+len(base)])==base,
             'B289 native ELF differs from actual B290 parent')
        changes=r.get('hook_changes',[])
        need(len(changes)==9 and len({int(h['address'],16) for h in changes})==9,
             'B290 nine exact hook sites')
        allowed={int(h['address'],16)-APP+j
                 for h in changes for j in range(4)}
        need(all(i in allowed or a==b for i,(a,b) in enumerate(zip(base,app))),
             'B290 parent modified outside exact nine CALLs')
        for h in changes:
            pc=int(h['address'],16)
            at=pc-APP
            dest=int(h['destination'],16)
            need(base[at:at+4].hex()==h['before'] and
                 app[at:at+4]==op_call(pc,dest) and
                 app[at:at+4].hex()==h['after'],
                 'B290 original/patch CALL mismatch at '+hex(pc))
        auto=elf_sections(z.read('B290_AUTO_CORE_REBASED_REVIEW_ONLY.elf'))
        fast=elf_sections(z.read('B290_RESONANT_FAST_REBASED_REVIEW_ONLY.elf'))
        ac=auto['.text'][1];fc=fast['.text'][1]
        need(len(ac)==2688 and len(fc)==228 and
             sha(ac)==r['auto_overlay_sha256'] and
             sha(fc)==r['fast_filter_overlay_sha256'],
             'B290 native overlay code checksum or geometry drift')
        need(app[len(base):]==ac+fc,'B290 appended native overlays changed')
        need(auto['.text'][0]==APP+len(base) and
             fast['.text'][0]==APP+len(base)+len(ac),
             'B290 overlay address placement')
        need(all(not sec.get(n,(0,b''))[1] for sec in (auto,fast)
                 for n in ('.data','.bss','.sdata','.sbss','.forbidden','.ram_text')),
             'overlay introduced static RAM')
        need(r['host_regressions_passed'] is True
             and 'PASS B288 host handoff:' in
                z.read('handoff_host_regression.log').decode()
             and 'PASS:' in z.read('filter_host_regression.log').decode(),
             'B290 host regression evidence absent')
        need(app[HOOK-APP:HOOK-APP+4]==base[HOOK-APP:HOOK-APP+4]
             and app[HOOK-APP:HOOK-APP+4]==b289.call(HOOK,pcs['normal_loop']),
             'emulator-only boot hook changed by B290')
    image[APP-BASE:APP-BASE+len(app)]=app
    return image,headers,aliases,pcs

def main():
    harness=b289.harness
    harness.input_fixture=fixture
    harness.HOOK=HOOK
    harness.B285_APP_SHA=B290_APP_SHA
    harness.OUTNAME=OUTNAME
    harness.PASS_STATUS=(
       'PASS B291 9/9 INTEGRATED FM855-BEHAVIOUR DRUM/SYNTH '
       'EMU AUDIO/STATE/DIGEST - REVIEW ONLY')
    harness.REPORT_INPUTS={
        'b290_native_zip_sha256':B290_SHA,
        'b290_integrated_app_sha256':B290_APP_SHA,
        'b290_native_parent_sha256':PARENT_SHA,
        'native_worker_design':'CPU0 six FM voices and Bass; CPU1 16 drum bus',
        'emulator_source':'B286 R2 / B289 nine-case injection',
        'b290_auto_core_overlay_bytes':2688,
        'b290_resonant_filter_overlay_bytes':228,
        'b290_static_ram_free':5876,
        'b290_flash_bank_gap':166820,
        'b290_nine_call_sites_verified':True,
        'auto_core_auto_activation_tested':False,
        'onboard_save_journal_tested':False,
        'prolonged_hardware_idle_tested':False,
        'physical_CPU1_timing_proven':False,
        'SAVE_PLAY_reset_fixed':False,
        'device_access':False,'firmware_generated':False,'flash_approved':False,
    }
    return harness.run()

if __name__=='__main__':
    raise SystemExit(main())
