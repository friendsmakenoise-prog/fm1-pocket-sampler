#!/usr/bin/env python3
"""FM-1_781 review-only link, inheriting 773->775->778->779->780 protections.

No physical-device USB or flash writes. Requires original JieLi toolchain and
stock/reference firmware on user's Mac. Independent review prior to flashing.
"""
from __future__ import annotations
import hashlib,os,zipfile
from pathlib import Path
import build_beta878_chop_only as parent
import build_beta881_delay_declick as previous
import beta882_tail_tune_controls as ctrl
from beta71_stage_d_finalize import inspect

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET=ctrl.TARGET
CANDIDATE=BUILD/'FM1_BBoy_Beta882_TailTune_FM-1_781_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta882_TailTune_Build_Report.txt'
PREFLIGHT=BUILD/'Beta882_TailTune_Preflight.txt'
BUNDLE=BUILD/'Beta882_TailTune_Review_Bundle.zip'


def make_transformers(old_patch,old_shadow,sha778):
    """Inherit pinned chain via Beta881, then wrap only 780->781 edit.

    SHA of the outer builder is temporarily 781; each 778/779/780 stage
    validates itself using its original, scope-restored target digest.
    """
    transform780, reverse780=previous.make_transformers(old_patch,old_shadow,sha778)
    def transform781(s775):return ctrl.patch(transform780(s775))
    def reverse781(s781):return reverse780(ctrl.shadow(s781))
    return transform781,reverse781


def main():
    src780,src781=ctrl.validate_lineage(ROOT)
    if ctrl.sha(src780)!=ctrl.PARENT_SHA or ctrl.sha(src781)!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: exact pinned 780->781 source lineage mismatch')
    old_patch,old_shadow,old_sha=parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA
    saved={name:getattr(parent,name) for name in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    transform,reverse=make_transformers(old_patch,old_shadow,old_sha)
    parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA=transform,reverse,ctrl.TARGET_SHA
    for name,val in (('TARGET',TARGET),('CANDIDATE',CANDIDATE),
                     ('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)):
        setattr(parent,name,val)
    try:
        parent.main()  # Original full JieLi compile/link, bank carry, boot/resource gates.
    finally:
        parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA=old_patch,old_shadow,old_sha
        for name,val in saved.items():setattr(parent,name,val)
    if not all(p.is_file() for p in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE)):
        raise SystemExit('STOP: missing required 781 firmware/preflight/review artifact')
    generated=parent.b871.b87.previous.parent.GENERATED/'bboy_beta43.c'
    if not generated.is_file() or ctrl.sha(generated.read_text())!=ctrl.TARGET_SHA:
        raise SystemExit('STOP: linked generated 781 source does not match pinned SHA')
    image=CANDIDATE.read_bytes()
    _,_,_,_,app=inspect(image,TARGET)
    if app.count(TARGET.encode())!=2 or app.count(ctrl.MARKER.encode())!=1:
        raise SystemExit('STOP: linked 781 identity or tail-control marker missing')
    for marker in ('BB881 WET OUTPUT DECLICK 780','BB87 DUAL COMP 773',
                   'BB77 SHARED FX1 ULAW DELAY 762'):
        if app.count(marker.encode())!=1:
            raise SystemExit('STOP: inherited linked DSP marker missing: '+marker)
    if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in PREFLIGHT.read_text():
        raise SystemExit('STOP: protected firmware preflight did not pass')
    original_report=REPORT.read_text()
    REPORT.write_text('\n'.join([
        'B-BOY BETA 8.8.2 / FM-1_781 -- FIVE-SECOND DELAY TAIL -- REVIEW ONLY',
        'DO NOT INSTALL WITHOUT SEPARATE INDEPENDENT BINARY / RESOURCE AUDIT.',
        'Exact 780 parent source SHA256: '+ctrl.PARENT_SHA,
        'Exact 781 linked source SHA256: '+ctrl.TARGET_SHA,
        'Final firmware SHA256: '+hashlib.sha256(image).hexdigest(),
        'Product identity: '+TARGET,
        'FX1 feedback K2 max 78% (formerly 88%); previously restored values clamped at audio-block prepare.',
        'FX1 tail limit 220500 output frames = 5.0 seconds after last nonzero send.',
        'FX1 wet-only 16384-frame (~372ms) final fade; dry and G.711 feedback path unchanged.',
        'No new static buffers or fields, no changed 2560-byte delay ring, no changes to 780 wet de-click.',
        'Unchanged: A/B/C ROM audio bank, compressor/duck, sequencer, USB, projects, LEDs, startup, recovery.',
        'Inherited 16KiB app reserve and 96KiB RAM limit enforced by original builder.',
        'CPU/performance and audible behavior MUST be verified on device.',
        'Companion firmware whitelist may need FM-1_781 support before USB transfer.',
        '',original_report
    ])+'\n')
    tmp=BUNDLE.with_suffix('.repack')
    with zipfile.ZipFile(BUNDLE,'r') as zin, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as zout:
        filenames=set()
        for info in zin.infolist():
            filenames.add(info.filename)
            zout.writestr(info.filename,REPORT.read_bytes() if info.filename==REPORT.name else zin.read(info.filename))
        for path in (Path(__file__),Path(ctrl.__file__)):
            if path.name not in filenames:zout.write(path,path.name)
    os.replace(tmp,BUNDLE)
    print('FM-1_781 REVIEW ONLY. DO NOT FLASH BEFORE INDEPENDENT AUDIT.')
    print('Generated source SHA256:',ctrl.TARGET_SHA)
    print('UPLOAD:',BUNDLE)

if __name__=='__main__':main()
