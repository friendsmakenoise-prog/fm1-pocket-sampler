#!/usr/bin/env python3
"""Beta 8.7 FM-1_773 performance two-bus VCA review-only Mac build.
Inherits every pinned firmware image, preflight and application/RAM safety gate.
Never talks to USB hardware or flashes the instrument.
"""
from __future__ import annotations
import hashlib,zipfile
from pathlib import Path
import build_beta86_gaptrim as previous
import beta87_dual_comp_controls as ctrl
from beta71_stage_d_finalize import inspect
ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm772_source.c'
TARGET='FM-1_773'
CANDIDATE=BUILD/'FM1_BBoy_Beta87_DualComp_FM-1_773_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta87_DualComp_Build_Report.txt'
PREFLIGHT=BUILD/'Beta87_DualComp_Preflight.txt'
BUNDLE=BUILD/'Beta87_DualComp_Review_Bundle.zip'

def sha(raw):return hashlib.sha256(raw).hexdigest()

def main():
    if not PIN.is_file() or ctrl.sha(PIN.read_text())!=ctrl.PARENT_SHA:
        raise SystemExit('STOP: missing exact audited 772 baseline source')
    oldpatch=previous.gaptrim.patch_main
    oldshadow=previous.gaptrim.shadow_main
    oldsettings={n:getattr(previous,n) for n in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    def patch_773(src):
        base=oldpatch(src)
        if base!=PIN.read_text():raise ValueError('STOP: generated FM-1_772 base not exactly audited source')
        return ctrl.patch(base)
    def shadow_773(src):return oldshadow(ctrl.shadow(src))
    for p in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE):p.unlink(missing_ok=True)
    previous.gaptrim.patch_main=patch_773
    previous.gaptrim.shadow_main=shadow_773
    for name,value in (('TARGET',TARGET),('CANDIDATE',CANDIDATE),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)):
        setattr(previous,name,value)
    try:
        previous.main()
    finally:
        previous.gaptrim.patch_main=oldpatch
        previous.gaptrim.shadow_main=oldshadow
        for n,v in oldsettings.items():setattr(previous,n,v)
    actual=previous.parent.GENERATED/'bboy_beta43.c'
    if not actual.is_file() or ctrl.sha(actual.read_text())!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: generated 773 source changed after inherited build')
    if not CANDIDATE.is_file() or not PREFLIGHT.is_file():
        raise SystemExit('STOP: missing signed/preflighted candidate outputs')
    raw=CANDIDATE.read_bytes()
    logical,outer,region,jlfs,app=inspect(raw,TARGET)
    if app.count(ctrl.MARKER.encode())!=1:
        raise SystemExit('STOP: compiled application missing unique VCA audit marker')
    if app.count(TARGET.encode())!=2:
        raise SystemExit('STOP: compiled firmware identity count changed')
    pre=PREFLIGHT.read_text()
    if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre:
        raise SystemExit('STOP: inherited firmware preflight not confirmed')
    REPORT.write_text('\n'.join([
        'FM-1 B-BOY BETA 8.7 / FM-1_773 — DUAL BUS COMPRESSOR (REVIEW ONLY)',
        'DO NOT FLASH WITHOUT SEPARATE FWSC AND RUNTIME SAFETY AUDIT.',
        'Input baseline FM-1_772 source SHA256: '+ctrl.PARENT_SHA,
        'Generated source SHA256: '+ctrl.TARGET_SHA,
        'Firmware SHA256: '+sha(raw),
        'MODE: Music normal HP-detector VCA or selected-pad sidechain, independent Drum VCA.',
        'UI: MIXER COMP K1=MUSIC K2=DRUM PRESETS=SIDECHAIN ON/OFF.',
        'UI: MIXER DUCK PRESETS selects P01..P16 trigger; GLO K4 MUSIC amount also works.',
        'BYPASS: old audio mixing/rendering path retained when both compressor amounts are zero.',
        'No new heap or audio buffers. 64-frame controller; no 64-bit runtime division.',
        'No automatic makeup gain. COMP is not a brickwall limiter.',
        'PRIOR PROFILE: 0x02..0x05 legacy development flash services remain disabled.',
        'INHERITED: all 16KB app reserve, 96KB static RAM and fast code guards unchanged.',
        'Hardware timing, clicking and gain staging NOT YET VALIDATED.',
    ])+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for p in (CANDIDATE,REPORT,PREFLIGHT,BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',
                  actual,previous.parent.GENERATED/'bb71_stage_d.c',
                  previous.parent.GENERATED/'bb721_arp_bridge.c',
                  previous.parent.GENERATED/'bb72_project_sync.c',
                  previous.parent.GENERATED/'bb71_project_format.h',
                  previous.parent.GENERATED/'bb71g_gap_read.c'):
            if not p.is_file():raise SystemExit('STOP: missing required review artifact '+str(p))
            z.write(p,p.name)
    print('REVIEW ONLY: '+str(CANDIDATE))
    print('UPLOAD: '+str(BUNDLE))
if __name__=='__main__':main()
