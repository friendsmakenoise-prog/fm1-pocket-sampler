#!/usr/bin/env python3
"""Build FM-1_756 duck-source UI fix over pinned audited 754/755.

Review-only: do not flash without independent FWSC/resource audit. The 7.2.1
parent still performs the inherited stock/OTA, samples, RAM and source checks.
This script verifies the exact 754 shadow and preserves existing audit assets.
"""
from __future__ import annotations
import hashlib, shutil, zipfile
from pathlib import Path
import build_beta721_musical_sync as parent
import beta73_workflow_controls as workflow
import beta731_drum_step_controls as drum
import beta74_fx_ui_controls as ui
import beta741_duck_source_controls as duck

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_756'
CANDIDATE=BUILD/f'FM1_BBoy_Beta741_DuckSource_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta741_DuckSource_Review_Bundle.zip'
REPORT=BUILD/'Beta741_DuckSource_Build_Report.txt'
PREFLIGHT=BUILD/'Beta741_DuckSource_Preflight.txt'
PINNED=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'
PINNED_755=ROOT/'hardware/ac791n/baselines/bboy_fm755_source.c'

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    if not PINNED.is_file() or sha(PINNED.read_bytes())!=ui.PARENT_SHA:
        raise SystemExit('STOP: pinned FM-1_754 review source missing or modified')
    if not PINNED_755.is_file() or sha(PINNED_755.read_bytes())!=duck.PARENT_SHA:
        raise SystemExit('STOP: pinned independently audited FM-1_755 source missing or modified')
    old_regen=parent.regen
    old_shadow=parent.sync.shadow_for_inherited
    old_target=parent.TARGET
    inherited=[BUILD/'Beta721_MusicalSync_Review_Bundle.zip',
               BUILD/'Beta721_MusicalSync_Build_Report.txt',
               BUILD/'Beta721_MusicalSync_Preflight.txt']
    saved={p:p.read_bytes() if p.is_file() else None for p in inherited}
    def regenerate():
        hashes=old_regen()
        path=parent.GENERATED/'bboy_beta43.c'
        src752=path.read_text()
        src753=workflow.patch(src752)
        if workflow.shadow(src753)!=src752:
            raise SystemExit('STOP: 7.3 source not reversibly generated')
        src754=drum.patch(src753)
        if drum.shadow(src754)!=src753 or ui.sha(src754)!=ui.PARENT_SHA:
            raise SystemExit('STOP: 754 source does not match actual audited hardware baseline')
        src755=ui.patch(src754)
        if ui.shadow(src755)!=src754 or sha(src755.encode())!=duck.PARENT_SHA or src755!=PINNED_755.read_text():
            raise SystemExit('STOP: 755 cannot be reproduced as the independently audited baseline')
        src756=duck.patch(src755)
        if duck.shadow(src756)!=src755:
            raise SystemExit('STOP: 756 cannot be reversed to 755')
        path.write_text(src756)
        hashes['bboy_beta43.c']=sha(path.read_bytes())
        return hashes
    def shadow_756(bridge_stripped: str):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected 7.4 inherited bridge-shadow input')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        src754=ui.shadow(duck.shadow(full))
        if src754.count(bridge)!=1:raise ValueError('STOP: bridge not unique')
        stripped754=src754.replace(bridge,'',1)
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            stripped754,workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_756
        parent.TARGET=TARGET
        parent.main() # Inherited build & protected checks; target 756
        if not inherited[2].is_file():
            raise SystemExit('STOP: inherited stock preflight was not produced')
        shutil.copyfile(inherited[2],PREFLIGHT)
    finally:
        parent.regen=old_regen
        parent.sync.shadow_for_inherited=old_shadow
        parent.TARGET=old_target
        for p,data in saved.items():
            if data is None:
                if p.is_file():p.unlink() # no inherited file existed before the run
            else:p.write_bytes(data)
    produced=BUILD/f'FM1_BBoy_Beta721_MusicalSync_{TARGET}_REVIEW_ONLY.fwsc'
    if not produced.is_file():raise SystemExit('STOP: FM-1_756 FWSC not produced')
    src_file=parent.GENERATED/'bboy_beta43.c'
    src=src_file.read_text()
    if duck.shadow(src)!=PINNED_755.read_text() or ui.shadow(duck.shadow(src))!=PINNED.read_text():
        raise SystemExit('STOP: compiled 756 source cannot reverse through pinned 755 to 754')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:
            raise SystemExit('STOP: linked app missing or duplicates marker: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    report=[
        'B-BOY BETA 7.4.1 / FM-1_756 - DRUM SOURCE SELECTION UI (REVIEW ONLY)',
        'NO FLASH before independent audit and Companion firmware allowlist update',
        'PINNED 755 SOURCE SHA256: '+duck.PARENT_SHA,
        'PINNED 754 SOURCE SHA256: '+ui.PARENT_SHA,
        'GENERATED 756 SOURCE SHA256: '+duck.sha(src),
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'UI: EDIT LEVEL > FILTER > COMP > DUCK; PRESETS in DUCK selects P01..P16.',
        'Source display uses the playable drum-key map: P01 KICK, P02 SNARE, etc.',
        'Six per-channel DUCK depth sliders unchanged, upper beat-repeat keys unchanged.',
        'No audible duck FX yet. No audio routing, project storage, flash writes or USB changes.',
        'Inherited all stock, OTA, RAM, bank, source-shadow, project sync checks.',
        'Companion v0.14.6 recognises up to FM-1_755 only; update BEFORE physical install.',
        'Independent compiled binary and resource audit REQUIRED.',
    ]
    REPORT.write_text('\n'.join(report)+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [CANDIDATE,REPORT,PREFLIGHT,
                  BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',
                  src_file,parent.GENERATED/'bb71_stage_d.c',
                  parent.GENERATED/'bb721_arp_bridge.c',
                  parent.GENERATED/'bb72_project_sync.c',
                  parent.GENERATED/'bb71_project_format.h',
                  parent.GENERATED/'bb71g_gap_read.c']:
            if not p.is_file():raise SystemExit('STOP: missing audit bundle file '+str(p))
            z.write(p,p.name)
    print('REVIEW ONLY: '+str(CANDIDATE))
    print('UPLOAD THIS FOR AUDIT: '+str(BUNDLE))

if __name__=='__main__':main()
