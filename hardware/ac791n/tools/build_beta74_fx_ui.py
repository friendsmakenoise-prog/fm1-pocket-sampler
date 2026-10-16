#!/usr/bin/env python3
"""Build FM-1_755 UI-foundation candidate from the *pinned* audited 754.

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

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_755'
CANDIDATE=BUILD/f'FM1_BBoy_Beta74_FxUi_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta74_FxUi_Review_Bundle.zip'
REPORT=BUILD/'Beta74_FxUi_Build_Report.txt'
PREFLIGHT=BUILD/'Beta74_FxUi_Preflight.txt'
PINNED=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    if not PINNED.is_file() or sha(PINNED.read_bytes())!=ui.PARENT_SHA:
        raise SystemExit('STOP: pinned FM-1_754 review source missing or modified')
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
        if ui.shadow(src755)!=src754:
            raise SystemExit('STOP: 755 cannot be reversed to 754')
        path.write_text(src755)
        hashes['bboy_beta43.c']=sha(path.read_bytes())
        return hashes
    def shadow_755(bridge_stripped: str):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected 7.4 inherited bridge-shadow input')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        src754=ui.shadow(full)
        if src754.count(bridge)!=1:raise ValueError('STOP: bridge not unique')
        stripped754=src754.replace(bridge,'',1)
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            stripped754,workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_755
        parent.TARGET=TARGET
        parent.main() # Inherited build & protect checks; target 755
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
    if not produced.is_file():raise SystemExit('STOP: FM-1_755 FWSC not produced')
    src_file=parent.GENERATED/'bboy_beta43.c'
    src=src_file.read_text()
    if ui.shadow(src)!=PINNED.read_text():
        raise SystemExit('STOP: compiled 755 source cannot reverse to pinned 754')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:
            raise SystemExit('STOP: linked app missing or duplicates marker: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    report=[
        'B-BOY BETA 7.4 PHASE 1 / FM-1_755 - MIXER FX UI FOUNDATION',
        'REVIEW ONLY — DO NOT FLASH BEFORE INDEPENDENT AUDIT',
        'PINNED PARENT 754: '+ui.PARENT_SHA,
        'GENERATED 755 SOURCE: '+ui.sha(src),
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'UI: EDIT=LEVEL/FILTER/COMP/DUCK, FX=DELAY/CRUSH/RETURN, MIXER GLO=MASTER.',
        'Mixer K1/K2/K3/K4/SELECT/ALGORITHM: A/B/C/FM/DR/BASS.',
        'Lower six white keys mute, upper four white keys select repeat divisions.',
        'Repeat state, filter, compressor, duck, delay, crush, master are CONTROL ONLY.',
        'NO audible FX, beat repeat, sampler reverse, LFO routing, or project-FX persistence in this version.',
        'FX retains APPLY Q behaviour in SYNTH/DRUM/BASS sequencers.',
        'Zero new audio buffers or persistent flash writes. Protected project/sampling untouched.',
        'Inherited preflight preserved. Independent compiled binary, RAM, CPU audit required.',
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
