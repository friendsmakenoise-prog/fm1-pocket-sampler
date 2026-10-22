#!/usr/bin/env python3
"""Review-only Beta 8.8.1 FM-1_780: 779 wet-only de-click source and link.

Reuses fully inherited pinned 773 -> 775 -> 778 hardware builder, the exact
779 transform, ROM bank carry, RAM/app reserves and protected boot preflight.
Never operates on physical FM-1 hardware or changes any flash permissions.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import zipfile
import os
import build_beta878_chop_only as parent
import beta880_memory_recovery_controls as ctrl779
import beta881_delay_declick_controls as ctrl

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET=ctrl.TARGET
CANDIDATE=BUILD/'FM1_BBoy_Beta881_DelayDeclick_FM-1_780_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta881_DelayDeclick_Build_Report.txt'
PREFLIGHT=BUILD/'Beta881_DelayDeclick_Preflight.txt'
BUNDLE=BUILD/'Beta881_DelayDeclick_Review_Bundle.zip'


def with_779_sha(callback, source):
    """The 779 transform reads a mutable SHA; scope it to 779 then restore."""
    before=ctrl779.TARGET_SHA
    try:
        ctrl779.TARGET_SHA=ctrl.PARENT_SHA
        return callback(source)
    finally:
        ctrl779.TARGET_SHA=before


def make_transformers(old_patch,old_shadow,pinned_778_sha):
    """778 validates 778, 779 validates 779, 780 validates 780.

    Critically no inherited pin is permanently overwritten with the outer
    target digest: this is the prior failure mode fixed in Beta 8.8.
    """
    def transform(s775):
        s778=parent.stage.run_parent_transform(parent.ctrl,pinned_778_sha,old_patch,s775)
        s779=with_779_sha(ctrl779.patch,s778)
        return ctrl.patch(s779)
    def reverse(s780):
        s779=ctrl.shadow(s780)
        s778=with_779_sha(ctrl779.shadow,s779)
        return parent.stage.run_parent_transform(parent.ctrl,pinned_778_sha,old_shadow,s778)
    return transform,reverse


def main():
    prior779,expected780=ctrl.validate_lineage(ROOT)
    if ctrl.sha(prior779)!=ctrl.PARENT_SHA or ctrl.sha(expected780)!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: 779 -> 780 hash-pinned source lineage invalid')
    old_patch,old_shadow,old_sha=parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA
    saved={key:getattr(parent,key) for key in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    transform,reverse=make_transformers(old_patch,old_shadow,old_sha)
    parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA=transform,reverse,ctrl.TARGET_SHA
    for key,value in (('TARGET',TARGET),('CANDIDATE',CANDIDATE),('REPORT',REPORT),
                      ('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)):
        setattr(parent,key,value)
    try:
        parent.main()
    finally:
        parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA=old_patch,old_shadow,old_sha
        for key,value in saved.items():setattr(parent,key,value)
    for f in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE):
        if not f.is_file():raise SystemExit('STOP: missing FM-1_780 required postlink artifact '+str(f))
    from beta71_stage_d_finalize import inspect
    source=parent.b871.b87.previous.parent.GENERATED/'bboy_beta43.c'
    if not source.is_file() or ctrl.sha(source.read_text())!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: generated linked 780 C source does not have expected SHA')
    img=CANDIDATE.read_bytes()
    _,_,_,_,app=inspect(img,TARGET)
    if app.count(TARGET.encode())!=2 or app.count(ctrl.MARKER.encode())!=1:
        raise SystemExit('STOP: final 780 identity or wet de-click marker missing or ambiguous')
    if app.count(b'BB87 DUAL COMP 773')!=1:
        raise SystemExit('STOP: existing compressor marker absent from linked app')
    if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in PREFLIGHT.read_text():
        raise SystemExit('STOP: linked FM-1_780 protected boot preflight not passed')
    report=REPORT.read_text()
    text='\n'.join([
        'B-BOY BETA 8.8.1 — FM-1_780 WET-ONLY DELAY DE-CLICK — REVIEW ONLY',
        'No installation approval: independent FWSC, resource and real-device tests required.',
        'Pinned parent C SHA (FM-1_779): '+ctrl.PARENT_SHA,
        'Generated C SHA (FM-1_780): '+ctrl.TARGET_SHA,
        'Linked candidate SHA256: '+hashlib.sha256(img).hexdigest(),
        'Linked candidate identity: '+TARGET,
        '8 bytes added to static RAM (wet interpolation state); actual linking determines RAM total.',
        'Wet return: 8-sample linear interpolation between adjacent decoded mu-law frames.',
        'Feedback input: original bb77_wet_hold, unchanged and unsmoothed.',
        'Unchanged FX1 ring: 2,560 bytes at 44.1kHz/8; tail: 352800 samples (8 seconds).',
        'Unchanged: delays/feedback levels, send paths, compressors, mutes, A/B/C ROM samples,',
        '  Beat Repeat retirement, LEDs, ROM storage policy, USB, project/snapshot, boot/recovery.',
        'Inherited original 16KiB flash reserve and 96KiB RAM ceiling are enforced.',
        'CPU overhead: one extra mu-law decode per eight output frames and a wet ramp step.',
        'CPU headroom and audible de-click benefit NOT validated on physical hardware.',
        'Companion version detection might need explicit FM-1_780 support before USB use.',
        '', report,
    ])
    REPORT.write_text(text)
    temp=BUNDLE.with_suffix('.repack')
    with zipfile.ZipFile(BUNDLE,'r') as src,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            dst.writestr(info.filename,REPORT.read_bytes() if info.filename==REPORT.name else src.read(info.filename))
        dst.write(Path(__file__),Path(__file__).name)
        dst.write(Path(ctrl.__file__),Path(ctrl.__file__).name)
    os.replace(temp,BUNDLE)
    print('REVIEW ONLY FM-1_780: do not flash until independent candidate audit.')
    print('Generated C source SHA256:',ctrl.TARGET_SHA)
    print('UPLOAD:',BUNDLE)

if __name__=='__main__':main()
