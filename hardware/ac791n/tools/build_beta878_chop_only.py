#!/usr/bin/env python3
"""Review-only FM-1_778: chop bounds + ON/OFF page LED status; LED scan EXACTLY FM-1_775, 774 custom banks.
Chains the corrected, fully hash-pinned 773 -> 775 builder, then applies the
exact 775 -> 778 reversible patch BEFORE linking. Never flashes devices.
"""
import zipfile
from pathlib import Path
import build_beta871_comp_punch as b871
import beta871_comp_punch_controls as prev_ctrl
import beta871_stage_order as stage
import beta871_sample_carry as carry
import beta878_chop_only_controls as ctrl

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_778'
CANDIDATE=BUILD/'FM1_BBoy_Beta878_ChopOnly_FM-1_778_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta878_ChopOnly_Build_Report.txt'
PREFLIGHT=BUILD/'Beta878_ChopOnly_Preflight.txt'
BUNDLE=BUILD/'Beta878_ChopOnly_Review_Bundle.zip'

def main():
    original=(b871.ctrl.patch,b871.ctrl.shadow,b871.ctrl.TARGET_SHA)
    saved={n:getattr(b871,n) for n in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    original_source_id=carry.SOURCE_ID
    def patch(s):
        s775=stage.run_parent_transform(b871.ctrl,original[2],original[0],s)
        return ctrl.patch(s775)
    def shadow(s):
        s775=ctrl.shadow(s)
        return stage.run_parent_transform(b871.ctrl,original[2],original[1],s775)
    for p in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE):p.unlink(missing_ok=True)
    b871.ctrl.patch=patch
    b871.ctrl.shadow=shadow
    b871.ctrl.TARGET_SHA=ctrl.TARGET_SHA
    carry.SOURCE_ID=TARGET
    for name,val in [('TARGET',TARGET),('CANDIDATE',CANDIDATE),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)]:
        setattr(b871,name,val)
    try:
        b871.main()
    finally:
        b871.ctrl.patch,b871.ctrl.shadow,b871.ctrl.TARGET_SHA=original
        carry.SOURCE_ID=original_source_id
        for name,val in saved.items():setattr(b871,name,val)
    if not CANDIDATE.is_file() or not BUNDLE.is_file():
        raise SystemExit('STOP: FM-1_778 linked firmware/review bundle missing')
    report=REPORT.read_text()
    if 'Generated stronger compressor source SHA: '+ctrl.TARGET_SHA not in report:
        raise SystemExit('STOP: expected FM-1_778 generated source hash missing')
    with zipfile.ZipFile(BUNDLE,'a',zipfile.ZIP_DEFLATED) as z:
        z.write(Path(__file__), 'build_beta878_chop_only.py')
        z.write(Path(__file__).with_name('beta878_chop_only_controls.py'),'beta878_chop_only_controls.py')
    print('FM-1_778 REVIEW ONLY; NO INSTALL UNTIL INDEPENDENT BINARY AUDIT')
    print('UPLOAD: '+str(BUNDLE))
if __name__=='__main__':main()
