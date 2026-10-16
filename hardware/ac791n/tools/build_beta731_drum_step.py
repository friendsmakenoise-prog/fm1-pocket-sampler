#!/usr/bin/env python3
"""B-Boy 7.3.1, FM-1_754: reviewed source only, independently audited before flash.

Inherits the entire 7.2.1 build, boot/recovery preflight, sample rebanking,
project sync, 7.3 workflow patch and source-shadow validation. Adds three
exact changes to the hardware-tested 753 source. No flash device operations.
"""
from __future__ import annotations
import hashlib, shutil, zipfile
from pathlib import Path
import build_beta721_musical_sync as parent
import beta73_workflow_controls as workflow
import beta731_drum_step_controls as fix

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_754'
CANDIDATE=BUILD/f'FM1_BBoy_Beta731_DrumStep_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta731_DrumStep_Review_Bundle.zip'
REPORT=BUILD/'Beta731_DrumStep_Build_Report.txt'
PREFLIGHT=BUILD/'Beta731_DrumStep_Preflight.txt'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()

def main():
    old_regen=parent.regen
    old_shadow=parent.sync.shadow_for_inherited
    old_target=parent.TARGET
    # The inherited 7.2.1 builder has fixed output report paths. Save and
    # restore the audited 752 artifacts; never overwrite the 753 audit bundle.
    inherited=[BUILD/'Beta721_MusicalSync_Review_Bundle.zip',
               BUILD/'Beta721_MusicalSync_Build_Report.txt',
               BUILD/'Beta721_MusicalSync_Preflight.txt']
    saved={p:p.read_bytes() if p.is_file() else None for p in inherited}
    def regen_731():
        hashes=old_regen()
        p=parent.GENERATED/'bboy_beta43.c'
        source752=p.read_text()
        source753=workflow.patch(source752)
        if fix.sha(source753)!=fix.PARENT_753_SHA or workflow.shadow(source753)!=source752:
            raise SystemExit('STOP: generated 753 does not match audited source')
        source754=fix.patch(source753)
        if fix.shadow(source754)!=source753:
            raise SystemExit('STOP: 754 source is not reversibly 753')
        p.write_text(source754)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_731(stripped: str):
        return old_shadow(fix.inherited_shadow_after_bridge_strip(
            stripped,workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regen_731
        parent.sync.shadow_for_inherited=shadow_731
        parent.TARGET=TARGET
        parent.main()   # all inherited boot/OTA, RAM, sample and USB checks
        if not inherited[2].is_file():
            raise SystemExit('STOP: inherited stock preflight was not produced')
        shutil.copyfile(inherited[2],PREFLIGHT)
    finally:
        parent.regen=old_regen
        parent.sync.shadow_for_inherited=old_shadow
        parent.TARGET=old_target
        for p,data in saved.items():
            if data is not None:p.write_bytes(data)
    produced=BUILD/f'FM1_BBoy_Beta721_MusicalSync_{TARGET}_REVIEW_ONLY.fwsc'
    if not produced.is_file():raise SystemExit('STOP: FM-1_754 FWSC not produced')
    src=(parent.GENERATED/'bboy_beta43.c').read_text()
    src753=fix.shadow(src)
    src752=workflow.shadow(src753)
    if fix.sha(src752)!=workflow.PARENT_SHA:
        raise SystemExit('STOP: inherited source identity mismatch')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    if app.count(fix.MARKER.encode())!=1 or app.count(workflow.MARKER.encode())!=1:
        raise SystemExit('STOP: linked 754 drum fix or 753 workflow marker missing')
    if app.count(b'BBOY COMPLETE MUSICAL ARP 721')!=1:
        raise SystemExit('STOP: proven musical project-save marker missing')
    CANDIDATE.write_bytes(produced.read_bytes())
    inherited_report=BUILD/'Beta721_MusicalSync_Build_Report.txt'
    old_report=inherited_report.read_text() if inherited_report.is_file() else '(parent report restored from baseline)'
    report=[
        'B-BOY BETA 7.3.1 / FM-1_754 - DRUM STEP SELECTION SAFEGUARD (REVIEW ONLY)',
        'DO NOT FLASH before independent audit of the actual compiled firmware.',
        'Actual generated source SHA-256: '+sha(src.encode()),
        'Audited 753 source SHA-256: '+fix.PARENT_753_SHA,
        'Audited 752 source SHA-256: '+workflow.PARENT_SHA,
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'New marker: '+fix.MARKER,
        'Stopped STEP: first drum pad press selects/auditions without editing; second same-pad press writes.',
        'Changing selected pad clears first-press latch (inherited bb52_select).',
        'Entering drum STEP clears latch, even if same pad selected before arming.',
        'WAIT/REC/OVR, synth/bass ARPs, project snapshots, USB unchanged.',
        'NO DEVICE FLASH WRITE/ERASE FUNCTIONS ADDED OR ENABLED.',
        '', 'INHERITED 7.2.1 REPORT (reference only):', old_report,
    ]
    REPORT.write_text('\n'.join(report)+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [CANDIDATE,REPORT,PREFLIGHT,BUILD/'Beta699_Build_Report.txt',
                  BUILD/'Beta699_Preflight.txt',parent.GENERATED/'bboy_beta43.c',
                  parent.GENERATED/'bb71_stage_d.c',parent.GENERATED/'bb721_arp_bridge.c',
                  parent.GENERATED/'bb72_project_sync.c',parent.GENERATED/'bb71_project_format.h',
                  parent.GENERATED/'bb71g_gap_read.c']:
            if not p.is_file():raise SystemExit('STOP: missing audit file '+str(p))
            z.write(p,p.name)
    print('REVIEW ONLY: '+str(CANDIDATE))
    print('UPLOAD: '+str(BUNDLE))

if __name__=='__main__':main()
