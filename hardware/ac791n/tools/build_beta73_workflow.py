#!/usr/bin/env python3
"""Candidate-only FM-1_753: step-arm workflow + bass/synth ARP parity.

Only alters the proven FM-1_752 C at pinned exact anchors. Inherited official
FWSC/boot/samples/USB/binary validators must all pass. No new persistent writes.
"""
from __future__ import annotations
import hashlib, zipfile, sys, shutil
from pathlib import Path
import build_beta721_musical_sync as parent
import beta73_workflow_controls as workflow

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_753'
CANDIDATE=BUILD/f'FM1_BBoy_Beta73_Workflow_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta73_Workflow_Review_Bundle.zip'
REPORT=BUILD/'Beta73_Workflow_Build_Report.txt'


def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()

def main():
    old_regen=parent.regen
    old_shadow=parent.sync.shadow_for_inherited
    old_target=parent.TARGET
    def regen_workflow():
        hashes=old_regen()  # exactly pinned 752 workflow + all inherited protections
        p=parent.GENERATED/'bboy_beta43.c'
        original=p.read_text()
        changed=workflow.patch(original)
        if workflow.shadow(changed)!=original:
            raise SystemExit('STOP: reversible parent source check failed')
        p.write_text(changed)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_workflow(real_source:str):
        # The parent's validate_stage_g_app already removed the musical ARP
        # bridge include before invoking this hook. Restore that include only
        # in the ephemeral validator shadow, reverse exactly to pinned 752,
        # then remove it again before the inherited 7.2/Stage G checks.
        # The compiled candidate and its C source are NEVER modified here.
        return old_shadow(workflow.shadow_after_parent_bridge_strip(real_source))
    # Inherited builder uses a fixed Beta721 review-bundle filename; preserve
    # the hardware-tested 752 archive and reports rather than overwriting them.
    old_files=[BUILD/'Beta721_MusicalSync_Review_Bundle.zip',
               BUILD/'Beta721_MusicalSync_Build_Report.txt',
               BUILD/'Beta721_MusicalSync_Preflight.txt']
    saved={p:p.read_bytes() if p.is_file() else None for p in old_files}
    try:
        parent.regen=regen_workflow
        parent.sync.shadow_for_inherited=shadow_workflow
        parent.TARGET=TARGET
        parent.main()
        # Capture the new preflight before restoring the pinned 752 reports.
        shutil.copyfile(old_files[2],BUILD/'Beta73_Workflow_Preflight.txt')
    finally:
        parent.regen=old_regen
        parent.sync.shadow_for_inherited=old_shadow
        parent.TARGET=old_target
        for p,data in saved.items():
            if data is not None:p.write_bytes(data)
    produced=BUILD/f'FM1_BBoy_Beta721_MusicalSync_{TARGET}_REVIEW_ONLY.fwsc'
    if not produced.is_file():raise SystemExit('STOP: inherited 7.2.1 build produced no candidate')
    source=(parent.GENERATED/'bboy_beta43.c').read_text()
    restored_parent=workflow.shadow(source)  # exact 752 SHA checked inside
    if not restored_parent:
        raise SystemExit('STOP: empty audited parent source')
    if source.count(workflow.MARKER)!=1:
        raise SystemExit('STOP: workflow marker missing or duplicated')
    from beta71_stage_d_finalize import inspect
    _, outer, _, _, app=inspect(produced.read_bytes(),TARGET)
    if app.count(workflow.MARKER.encode())!=1:raise SystemExit('STOP: workflow marker not in linked app')
    if app.count(b'BBOY COMPLETE MUSICAL ARP 721')!=1:raise SystemExit('STOP: known-working ARP save marker missing')
    CANDIDATE.write_bytes(produced.read_bytes())
    old_report=(BUILD/'Beta721_MusicalSync_Build_Report.txt').read_text()
    info=[
      'B-BOY BETA 7.3 / FM-1_753 WORKFLOW REFINEMENTS - REVIEW ONLY',
      'Compiled parent: hardware-tested FM-1_752, source SHA '+workflow.PARENT_SHA,
      'New generated C SHA256: '+sha(source.encode()),
      'Firmware SHA256: '+sha(CANDIDATE.read_bytes()),
      'Firmware marker: '+workflow.MARKER,
      'STOP mode: audition/select only; REC arm: OFF -> STEP -> WAIT -> REC -> OVR -> OFF.',
      'WAIT retains on-first-key transport capture; ARP physical keys no longer recorded as ordinary step-zero notes.',
      'Bass arp modes: UP, DOWN, UPDN, RANDOM; 1/32, 1/16, 1/8, 1/8T, 1/16T.',
      'Bass saved legacy rate indices 0..2 preserved, print-to-sequencer continues through same event buffers.',
      'FM ARP printed events marked orange, as on Bass sequencer.',
      'Live local ARP note released at transition to shared SEQ clock.',
      'NO MODIFICATION: project snapshot format, USB transfer, persistent flash, stock recovery.',
      'Firmware source and binary must be independently audited before flashing.',
      '', 'INHERITED MAC BUILD REPORT:', old_report,
    ]
    REPORT.write_text('\n'.join(info)+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [CANDIDATE,REPORT,BUILD/'Beta73_Workflow_Preflight.txt',
                  BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',
                  parent.GENERATED/'bboy_beta43.c',parent.GENERATED/'bb71_stage_d.c',
                  parent.GENERATED/'bb721_arp_bridge.c',parent.GENERATED/'bb72_project_sync.c',
                  parent.GENERATED/'bb71_project_format.h',parent.GENERATED/'bb71g_gap_read.c']:
            if not p.is_file():raise SystemExit('STOP: missing audit artifact '+str(p))
            z.write(p,p.name)
    print('REVIEW ONLY. DO NOT FLASH: '+str(CANDIDATE))
    print('UPLOAD: '+str(BUNDLE))

if __name__=='__main__':main()
