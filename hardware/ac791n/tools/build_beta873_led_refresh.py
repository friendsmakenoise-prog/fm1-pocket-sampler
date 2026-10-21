#!/usr/bin/env python3
"""FM-1_777 review-only build. FM-1_773 -> 775 -> 776 -> 777 exact hash-pinned sources.

Reuses original vendor toolchain, memory guards, boot/OTA preflight and
FM-1_774 user sample-bank carry-forward. NO USB install or flash writes.
"""
import zipfile
from pathlib import Path
import build_beta872_chop_led as b872
import beta871_stage_order as stage
import beta871_sample_carry as carry
import beta873_led_heartbeat_controls as ctrl

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_777'
CANDIDATE=BUILD/'FM1_BBoy_Beta873_LEDRefresh_FM-1_777_REVIEW_ONLY.fwsc'
REPORT=BUILD/'Beta873_LEDRefresh_Build_Report.txt'
PREFLIGHT=BUILD/'Beta873_LEDRefresh_Preflight.txt'
BUNDLE=BUILD/'Beta873_LEDRefresh_Review_Bundle.zip'

def main():
    original=(b872.ctrl.patch,b872.ctrl.shadow,b872.ctrl.TARGET_SHA)
    saved={n:getattr(b872,n) for n in ('TARGET','CANDIDATE','REPORT','PREFLIGHT','BUNDLE')}
    original_source_id=carry.SOURCE_ID
    def patch(s):
        s776=stage.run_parent_transform(b872.ctrl,original[2],original[0],s)
        return ctrl.patch(s776)
    def shadow(s):
        s776=ctrl.shadow(s)
        return stage.run_parent_transform(b872.ctrl,original[2],original[1],s776)
    for p in (CANDIDATE,REPORT,PREFLIGHT,BUNDLE):p.unlink(missing_ok=True)
    b872.ctrl.patch=patch
    b872.ctrl.shadow=shadow
    b872.ctrl.TARGET_SHA=ctrl.TARGET_SHA
    carry.SOURCE_ID=TARGET
    for name,value in [('TARGET',TARGET),('CANDIDATE',CANDIDATE),('REPORT',REPORT),('PREFLIGHT',PREFLIGHT),('BUNDLE',BUNDLE)]:
        setattr(b872,name,value)
    try:
        b872.main()
    finally:
        b872.ctrl.patch,b872.ctrl.shadow,b872.ctrl.TARGET_SHA=original
        carry.SOURCE_ID=original_source_id
        for name,value in saved.items():setattr(b872,name,value)
    if not CANDIDATE.is_file() or not BUNDLE.is_file():
        raise SystemExit('STOP: FM-1_777 linked firmware/review bundle missing')
    report=REPORT.read_text()
    if 'Generated stronger compressor source SHA: '+ctrl.TARGET_SHA not in report:
        raise SystemExit('STOP: generated FM-1_777 source fingerprint missing')
    with zipfile.ZipFile(BUNDLE,'a',zipfile.ZIP_DEFLATED) as z:
        z.write(Path(__file__), 'build_beta873_led_refresh.py')
        z.write(Path(__file__).with_name('beta873_led_heartbeat_controls.py'), 'beta873_led_heartbeat_controls.py')
    print('FM-1_777 REVIEW ONLY. NO INSTALL UNTIL INDEPENDENT BINARY AUDIT.')
    print('UPLOAD: '+str(BUNDLE))
if __name__=='__main__':main()
