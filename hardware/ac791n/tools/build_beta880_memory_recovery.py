#!/usr/bin/env python3
"""FM-1_779 review-only linked build: reuse all FM-1_778 release protections."""
from __future__ import annotations
import hashlib
from pathlib import Path
import build_beta878_chop_only as parent
import beta880_memory_recovery_controls as ctrl

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / 'hardware/ac791n/build'
TARGET = 'FM-1_779'
CANDIDATE = BUILD/'FM1_BBoy_Beta880_MemoryRecovery_FM-1_779_REVIEW_ONLY.fwsc'
REPORT = BUILD/'Beta880_MemoryRecovery_Build_Report.txt'
PREFLIGHT = BUILD/'Beta880_MemoryRecovery_Preflight.txt'
BUNDLE = BUILD/'Beta880_MemoryRecovery_Review_Bundle.zip'


def make_transformers(old_patch, old_shadow, pinned_778_hash):
    """Keep 778's exact SHA guard while the outer builder expects 779.

    Both historical transformations dynamically read beta878's TARGET_SHA.
    The inherited 778 builder needs the new 779 hash between calls to
    validate the final generated source. Scope each original operation to
    778's own pinned hash; always restore 779 even on any exception.
    """
    def transform(s775):
        s778 = parent.stage.run_parent_transform(
            parent.ctrl, pinned_778_hash, old_patch, s775)
        return ctrl.patch(s778)

    def reverse(s779):
        s778 = ctrl.shadow(s779)
        return parent.stage.run_parent_transform(
            parent.ctrl, pinned_778_hash, old_shadow, s778)

    return transform, reverse


def main():
    expected = ctrl.initialise_target_from_pinned_sources(ROOT)
    old_patch,old_shadow,old_target = parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA
    saved = {n:getattr(parent,n) for n in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    transform,reverse=make_transformers(old_patch,old_shadow,old_target)
    parent.ctrl.patch=transform
    parent.ctrl.shadow=reverse
    parent.ctrl.TARGET_SHA=expected
    for n,v in [('TARGET',TARGET),('CANDIDATE',CANDIDATE),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)]:
        setattr(parent,n,v)
    try:
        parent.main()  # Original 773 -> 775 -> 778 chain, resource gates, ROM sample carry, OTA preflight.
    finally:
        parent.ctrl.patch,parent.ctrl.shadow,parent.ctrl.TARGET_SHA=old_patch,old_shadow,old_target
        for n,value in saved.items():setattr(parent,n,value)
    if not all(p.is_file() for p in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE)):
        raise SystemExit('STOP: FM-1_779 review artifacts missing')
    pre = PREFLIGHT.read_text()
    if 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre:
        raise SystemExit('STOP: original boot/OTA preflight not confirmed')
    from beta71_stage_d_finalize import inspect
    _,_,_,_,app = inspect(CANDIDATE.read_bytes(), TARGET)
    if app.count(TARGET.encode())!=2 or app.count(b'BB87 DUAL COMP 773')!=1:
        raise SystemExit('STOP: FM-1_779 identity or compressor marker invalid')
    # Application-space savings are measured by the REAL JieLi linked code,
    # never by subtracting C source lengths. Static RAM verified by inherited gate.
    prior = REPORT.read_text()
    header = ('B-BOY BETA 8.8 / FM-1_779 — REVIEW ONLY: MEMORY RECOVERY\n'
              'DO NOT FLASH until independent compiled-image + recovery + RAM audit.\n'
              'Change: Beat Repeat DSP and upper-key action REMOVED; mute actions preserved.\n'
              'Change: shared FX1 ring 3072 -> 2560 bytes (512 static RAM freed).\n'
              'Unchanged: eight-second delay tail, feedback, send routing, compressors,\n'
              '  A/B/C 230400-byte custom sample bank, boot/OTA, USB, project format, LED scan.\n'
              'Source 778 SHA256: ' + ctrl.PARENT_SHA + '\n'
              'Generated source 779 SHA256: ' + expected + '\n'
              'Source reverse-shadow: byte-exact 778 PASS.\n'
              'Actual linked FWSC SHA256: ' + hashlib.sha256(CANDIDATE.read_bytes()).hexdigest() + '\n'
              'Mac hardware listening test still required.\n\n')
    REPORT.write_text(header + prior)
    # Update report inside bundle because parent already zipped it.
    import zipfile,os
    # Rather than append duplicate ZIP member names, rebuild archive deterministically.
    temp=BUNDLE.with_suffix('.tmp')
    with zipfile.ZipFile(BUNDLE,'r') as zin,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            if info.filename==REPORT.name:
                zout.writestr(REPORT.name,REPORT.read_bytes())
            else:
                zout.writestr(info,zin.read(info.filename))
        zout.write(Path(__file__),Path(__file__).name)
        zout.write(Path(ctrl.__file__),Path(ctrl.__file__).name)
    os.replace(temp,BUNDLE)
    print('REVIEW ONLY — FM-1_779 not approved for installation.')
    print('Generated source SHA256:',expected)
    print('UPLOAD:',BUNDLE)

if __name__=='__main__':main()
