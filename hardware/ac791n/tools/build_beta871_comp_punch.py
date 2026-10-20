#!/usr/bin/env python3
"""FM-1_775: stronger, smaller shared VCA DSP plus exact FM-1_774 A/B/C bank.
Uses inherited FM-1_772 -> FM-1_773 build protections, strict hash-pinned
source edit 773 -> 775, and independent sample-only post-link repack.
REVIEW ONLY: no USB/device/flash operations. DO NOT FLASH BEFORE AUDIT.
"""
from __future__ import annotations
import hashlib,zipfile
from pathlib import Path
import build_beta87_dual_comp as b87
import beta871_comp_punch_controls as ctrl
import beta871_stage_order as stage
from beta871_sample_carry import move_bank,sha as bytesha
from beta71_stage_d_finalize import inspect
ROOT=Path(__file__).resolve().parents[3]
HW=ROOT/'hardware/ac791n'
BUILD=HW/'build'
PIN=HW/'baselines/bboy_fm773_source.c'
BANK_FIRMWARE=HW/'baselines/bboy_fm774_sample_base.fwsc'
SIGNATURE=HW/'tools/beta871_oldbank_signature.bin'
TARGET='FM-1_775'
CANDIDATE=BUILD/'FM1_BBoy_Beta871_CompPunch_FM-1_775_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta871_CompPunch_Build_Report.txt'
PREFLIGHT=BUILD/'Beta871_CompPunch_Preflight.txt'
BUNDLE=BUILD/'Beta871_CompPunch_Review_Bundle.zip'

def main():
    if not PIN.is_file() or ctrl.sha(PIN.read_text())!=ctrl.PARENT_SHA:
        raise SystemExit('STOP: wrong or missing exact audited FM-1_773 source')
    if not BANK_FIRMWARE.is_file() or not SIGNATURE.is_file():
        raise SystemExit('STOP: missing pinned FM-1_774 sample bank or 773 ROM fingerprint')
    old_patch=b87.ctrl.patch
    old_shadow=b87.ctrl.shadow
    old_target_hash=b87.ctrl.TARGET_SHA
    outputs={n:getattr(b87,n) for n in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    scratch=BUILD/'FM1_BBoy_Beta871_FM775_PREBANK_INTERNAL.fwsc'
    internal_report=BUILD/'Beta871_Prebank_Internal_Build_Report.txt'
    internal_preflight=BUILD/'Beta871_Prebank_Internal_Preflight.txt'
    internal_bundle=BUILD/'Beta871_Prebank_Internal_Review_Bundle.zip'
    # Beta 8.7's hash-pinned patch and shadow read their module TARGET_SHA.
    # Keep the inherited stage pinned to the exact 773 digest, not 775.
    # The outer b87 builder still validates final output against 775.
    def patch(s):
        source773=stage.run_parent_transform(b87.ctrl,old_target_hash,old_patch,s)
        return ctrl.patch(source773)
    def shadow(s):
        source773=ctrl.shadow(s)
        return stage.run_parent_transform(b87.ctrl,old_target_hash,old_shadow,source773)
    for path in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE,scratch,internal_report,internal_preflight,internal_bundle):path.unlink(missing_ok=True)
    b87.ctrl.patch=patch
    b87.ctrl.shadow=shadow
    b87.ctrl.TARGET_SHA=ctrl.TARGET_SHA
    for n,value in [('TARGET',TARGET),('CANDIDATE',scratch),('REPORT',internal_report),('PREFLIGHT',internal_preflight),('BUNDLE',internal_bundle)]:
        setattr(b87,n,value)
    try:
        b87.main()
    finally:
        b87.ctrl.patch=old_patch
        b87.ctrl.shadow=old_shadow
        b87.ctrl.TARGET_SHA=old_target_hash
        for n,value in outputs.items():setattr(b87,n,value)
    generated=b87.previous.parent.GENERATED/'bboy_beta43.c'
    if ctrl.sha(generated.read_text())!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: linked generated DSP source has incorrect digest')
    if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in internal_preflight.read_text():
        raise SystemExit('STOP: inherited preflight gate not passed')
    compiled=scratch.read_bytes()
    out,metrics=move_bank(compiled,BANK_FIRMWARE.read_bytes(),SIGNATURE.read_bytes())
    _,_,_,_,app=inspect(out,TARGET)
    if app.count(b'BB87 DUAL COMP 773')!=1 or app.count(TARGET.encode())!=2:
        raise SystemExit('STOP: original shared two-bus compressor marker or new firmware identity missing')
    CANDIDATE.write_bytes(out)
    from subprocess import run
    import sys
    pre=run([sys.executable,str(HW/'tools/preflight.py'),str(CANDIDATE)],cwd=ROOT,text=True,capture_output=True)
    PREFLIGHT.write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        CANDIDATE.unlink(missing_ok=True)
        raise SystemExit('STOP: sample refreshed 775 failed outer/boot preflight: '+pre.stdout+pre.stderr)
    REPORT.write_text('\n'.join([
        'B-BOY BETA 8.7.1 FM-1_775 — STRONGER COMPRESSION + 774 SAMPLE CARRY (REVIEW ONLY)',
        'NO INSTALL APPROVAL. Compiled firmware must pass separate independent audit.',
        'Original 773 source SHA: '+ctrl.PARENT_SHA,
        'Generated stronger compressor source SHA: '+ctrl.TARGET_SHA,
        'Final firmware SHA256: '+bytesha(out),
        'Pre-bank compiled firmware SHA256: '+metrics['old_fw_sha'],
        'Pinned FM-1_774 current-bank firmware SHA256: '+bytesha(BANK_FIRMWARE.read_bytes()),
        'Carried A/B/C bank SHA256: '+metrics['bank_sha'],
        'Relocated ROM bank application offset: '+hex(metrics['bank_offset']),
        'NORMAL VCA: fixed-point gain curve; maximum reduction about -12dB versus previous ~-6dB.',
        'MUSIC HP detector, separate DRUM detector, normal/selected pad sidechain unchanged.',
        'NO: auto makeup gain, new DSP buffers, heap, flash writes, sample changes.',
        'NO CHANGES: project sync, mixer UI, sequencers, delay/beat repeat or LCD driver.',
        'Original 16KB app reserve, 96KB static RAM, fast RAM limits are UNCHANGED.',
        'ROM bank replaced only after protected full link, with independent 774 digest checks.',
        'The currently installed compressor behaviour and runtime CPU load still need hardware validation.',
    ])+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for path in (CANDIDATE,REPORT,PREFLIGHT,internal_report,internal_preflight,generated,
                     b87.previous.parent.GENERATED/'bb71_stage_d.c',
                     b87.previous.parent.GENERATED/'bb721_arp_bridge.c',
                     b87.previous.parent.GENERATED/'bb72_project_sync.c',
                     b87.previous.parent.GENERATED/'bb71_project_format.h',
                     b87.previous.parent.GENERATED/'bb71g_gap_read.c'):
            if not path.is_file():raise SystemExit('STOP: missing required review artifact '+str(path))
            z.write(path,path.name)
    # Prevent confusing a pre-bank linked image with the correct custom-sample build.
    scratch.unlink(missing_ok=True)
    internal_bundle.unlink(missing_ok=True)
    print('REVIEW ONLY: '+str(CANDIDATE))
    print('SHA256: '+bytesha(out))
    print('UPLOAD: '+str(BUNDLE))
if __name__=='__main__':main()
