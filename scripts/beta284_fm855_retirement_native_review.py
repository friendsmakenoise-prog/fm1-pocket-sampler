#!/usr/bin/env python3
"""B284: authentic native CPU1 retirement diagnostic BASE link. REVIEW ONLY.

Reuses the exact B275 native runner, but inserts the source-reviewed B283 R1
diagnostic into B251 transport + render header *before* the original B275 drum
transform. Compiles B265 diagnostic footer for host syntax only. DOES NOT
rebase B265/B271 overlays, create firmware, access MIDI/USB, or flash.
"""
from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
# Also works when this module is loaded by unittest discover from repo root.
sys.path.insert(0,str(ROOT/'scripts'))
import beta275_core_drum_review as parent
import beta283_pad_retirement_diagnostic_review as b283
from b275_source_edit import edit as original_edit
SOURCE_SHA={
    'transport': '5dbffecfb364c5bd6f21b60fc3f7b2f3508c5b0999c8502643efb4fec8156252',
    'render': '66377a67856a58b64a9e242f6695914bfb5df9a76e5f424876d4ea9795801a2d',
    'policy': '56fa9209cd52f8e1d7e7615d6df35e31970b7a5c45f8293e552958cc786ad3bf',
}
ARTIFACT='B284_CPU1_RETIREMENT_NATIVE_BASE_REVIEW_ONLY.zip'

def sha(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()

def check(code: bool, message: str) -> None:
    if not code:
        raise ValueError('STOP B284: '+message)

def compose_base(main: str, transport: str, render: str):
    # Compare archive sources against exactly the B283 R0 audited inputs.
    # Both source and rebase anchor drift must fail before the target linker.
    check(sha(transport)==SOURCE_SHA['transport'], 'pinned B251 transport drift')
    check(sha(render)==SOURCE_SHA['render'], 'pinned B250 header drift')
    revised_transport=b283.transport(transport)
    revised_render=b283.render(render)
    result=original_edit(main,revised_transport,revised_render)
    check('b283_note_digest' in result[1] and 'b275_worker()' in result[1],
          'CPU1 transport lost worker or diagnostic')
    check('b283_note_digest' in result[2] and 'b275_output_digest' in result[2],
          'render lost both B283 and B275 guards')
    return result

def prepare_policy() -> str:
    original=(ROOT/'scripts/b265_live.c').read_text()
    check(sha(original)==SOURCE_SHA['policy'], 'pinned B265 overlay source drift')
    proposed=b283.policy(original)
    check('WORK/FLASH' in proposed and 'WORK/DIGEST' in proposed,
          'R1 flash/worker diagnostic display missing')
    check('if(!gate()[6])gate()[6]=11u' in proposed,
          'first-flash-retirement capture missing')
    return proposed

def stage_zip(out: Path, report: dict) -> int:
    # Called even for native STOP; always preserve original B275 diagnostics.
    try:
        policy=prepare_policy()
        (out/'b265_live_b283.c').write_text(policy)
        (out/'b259_power.h').write_bytes((ROOT/'scripts/b259_power.h').read_bytes())
        (out/'b265_policy.h').write_bytes((ROOT/'scripts/b265_policy.h').read_bytes())
        report['b283_r1_policy_source_sha256']=sha(policy)
        report['b283_first_failure_mailbox']='pad0[6]; CPU0 only'
        report['b283_flash_guard_traced']=True
        if report.get('guards_pass'):
            parent.run(
                ['cc','-std=c11','-Wall','-Wextra','-Werror',
                 '-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',
                 '-I',out,out/'b265_live_b283.c'],
                'b284_auto_overlay_host_syntax.log',out)
            report['b283_overlay_host_syntax_pass']=True
            symbols=(out/'symbols.txt').read_text()
            check('b283_note_digest' in symbols, 'linked diagnostic symbol missing')
            main=(out/'main_b275.c').read_text()
            transport=(out/'b251_transport.c').read_text()
            render=(out/'b250_render.h').read_text()
            check('b275_snapshot();' in main and 'b275_worker();' in transport,
                  'linked drum behavior source drift')
            check('b283_note(1u)' in transport and 'b283_note(10u)' in transport,
                  'diagnostic failure categories missing')
            check('b283_note_digest();' in render, 'digest failure latch missing')
            check('JOB_TICKS 24000u' in transport and 'HALF_TICKS 120000u' in transport,
                  'worker deadlines changed')
            report.update(
                status='PASS B284 NATIVE BASE DIAGNOSTIC LINK - REVIEW ONLY',
                b283_diagnostic_symbol_linked=True,
                worker_cutoff_policy_unchanged=True,
                ram_static_free_verified=report.get('static_ram_free'),
                fm855_rebase_complete=False,
                fm855_auto_filter_overlays_linked=False,
                hardware_timing_proven=False,
                physical_flash_approved=False)
    except (Exception,SystemExit) as e:
        report['guards_pass']=False
        report['status']='STOP B284: '+str(e)
    # Historical B275 output is NOT an FM855 binary; report that explicitly.
    report.update(
        stage='B284_BASE_NATIVE_ONLY',
        firmware_generated=False,
        device_access=False,
        flash_approved=False,
        read_only=True,
        parent_b275_pinned_archive_sha256=parent.ARCH_SHA,
        b283_original_upload_sha256='6776103cbf41b5fc247e5d83d9caadb6ca765b765a0de1f4fdc1d9d09127c686')
    (out/'receipt.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    destination=out/ARTIFACT
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.is_file() and f!=destination and f.suffix in (
                '.c','.h','.o','.elf','.ld','.json','.txt','.log'):
                z.write(f,f.name)
    with zipfile.ZipFile(destination) as z:
        check(z.testzip() is None, 'review archive CRC')
        check('receipt.json' in z.namelist(), 'missing receipt')
    print(report['status'])
    print('UPLOAD:', destination)
    print('REVIEW ONLY - NO FWSC - DO NOT FLASH')
    return 0 if report.get('guards_pass') else 1

def main() -> int:
    # B275 main catches compilation errors and emits a STOP receipt.
    # Replace only two Python callable entrypoints; no files changed in repo.
    parent.edit=compose_base
    parent.stage_zip=stage_zip
    return parent.main()

if __name__=='__main__':
    raise SystemExit(main())
