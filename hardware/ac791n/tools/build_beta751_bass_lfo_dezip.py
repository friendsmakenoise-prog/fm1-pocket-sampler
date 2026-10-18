#!/usr/bin/env python3
"""Build review-only FM-1_758 Bass modulation refinement from exact FM-1_757 audit source.

Retains historical parent boot/OTA/sample/USB gate and stock firmware pinning.
Does not talk to a device; independent binary/resource audit REQUIRED.
"""
from __future__ import annotations
import hashlib,shutil,zipfile
from pathlib import Path
import build_beta721_musical_sync as parent
import beta73_workflow_controls as workflow
import beta731_drum_step_controls as drum
import beta74_fx_ui_controls as ui
import beta741_duck_source_controls as duck
import beta75_filter_lfo_controls as fx
import beta751_bass_lfo_dezip_controls as fix

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_758'
PIN_754=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'
PIN_755=ROOT/'hardware/ac791n/baselines/bboy_fm755_source.c'
PIN_756=ROOT/'hardware/ac791n/baselines/bboy_fm756_source.c'
PIN_757=ROOT/'hardware/ac791n/baselines/bboy_fm757_source.c'
CANDIDATE=BUILD/f'FM1_BBoy_Beta751_BassLfoDezip_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta751_BassLfoDezip_Review_Bundle.zip'
REPORT=BUILD/'Beta751_BassLfoDezip_Build_Report.txt'
PREFLIGHT=BUILD/'Beta751_BassLfoDezip_Preflight.txt'

def sha(value):return hashlib.sha256(value).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    for path,expected in ((PIN_754,ui.PARENT_SHA),(PIN_755,duck.PARENT_SHA),(PIN_756,fx.PARENT_SHA),(PIN_757,fix.PARENT_SHA)):
        if not path.is_file() or sha(path.read_bytes())!=expected:
            raise SystemExit('STOP: required pinned audited source missing or altered: '+str(path))
    old_regen=parent.regen
    old_shadow=parent.sync.shadow_for_inherited
    old_target=parent.TARGET
    inherited=[BUILD/'Beta721_MusicalSync_Review_Bundle.zip',
               BUILD/'Beta721_MusicalSync_Build_Report.txt',
               BUILD/'Beta721_MusicalSync_Preflight.txt']
    saved={p:p.read_bytes() if p.is_file() else None for p in inherited}
    def regenerate():
        hashes=old_regen()
        p=parent.GENERATED/'bboy_beta43.c'
        src752=p.read_text()
        src753=workflow.patch(src752)
        src754=drum.patch(src753)
        if drum.shadow(src754)!=src753 or ui.sha(src754)!=ui.PARENT_SHA or src754!=PIN_754.read_text():
            raise SystemExit('STOP: 754 source lineage differs from pinned audit')
        src755=ui.patch(src754)
        if ui.shadow(src755)!=src754 or duck.sha(src755)!=duck.PARENT_SHA or src755!=PIN_755.read_text():
            raise SystemExit('STOP: 755 source lineage differs from pinned audit')
        src756=duck.patch(src755)
        if duck.shadow(src756)!=src755 or fx.sha(src756)!=fx.PARENT_SHA or src756!=PIN_756.read_text():
            raise SystemExit('STOP: 756 source lineage differs from pinned audit')
        src757=fx.patch(src756)
        if fx.shadow(src757)!=src756 or fix.sha(src757)!=fix.PARENT_SHA or src757!=PIN_757.read_text():
            raise SystemExit('STOP: 757 source differs from independently audited parent')
        src758=fix.patch(src757)
        if fix.shadow(src758)!=src757:
            raise SystemExit('STOP: 758 not exactly reversible to 757')
        p.write_text(src758)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_758(bridge_stripped):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected legacy bridge-stripped source')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        src754=ui.shadow(duck.shadow(fx.shadow(fix.shadow(full))))
        if src754.count(bridge)!=1:raise ValueError('STOP: legacy 721 bridge is missing')
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            src754.replace(bridge,'',1),workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_758
        parent.TARGET=TARGET
        parent.main()
        if not inherited[2].is_file():
            raise SystemExit('STOP: inherited stock preflight missing')
        shutil.copyfile(inherited[2],PREFLIGHT)
    finally:
        parent.regen=old_regen
        parent.sync.shadow_for_inherited=old_shadow
        parent.TARGET=old_target
        for p,data in saved.items():
            if data is None:p.unlink(missing_ok=True)
            else:p.write_bytes(data)
    produced=BUILD/f'FM1_BBoy_Beta721_MusicalSync_{TARGET}_REVIEW_ONLY.fwsc'
    if not produced.is_file():raise SystemExit('STOP: linked FM-1_758 not produced')
    source_path=parent.GENERATED/'bboy_beta43.c'
    src=source_path.read_text()
    if fix.shadow(src)!=PIN_757.read_text():
        raise SystemExit('STOP: final compiler input not reversible to exact audited 757')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (fix.MARKER,fx.MARKER,duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:raise SystemExit('STOP: linked marker missing/duplicated: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    REPORT.write_text('\n'.join([
        'B-BOY BETA 7.5.1 / FM-1_758 - BASS FILTER LFO DEZIP (REVIEW ONLY)',
        'DO NOT FLASH until independent compiled firmware and resource audit.',
        'PINNED FM-1_757 SOURCE SHA-256: '+fix.PARENT_SHA,
        'GENERATED FM-1_758 SOURCE SHA-256: '+fix.sha(src),
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'FIX: bass LFO at OPEN uses stable unipolar LP mapping (no abs(mod) cusp).',
        'FIX: bass filter stays enabled through zero crossing while routed LFO active.',
        'FIX: bass cutoff alpha slews at audio rate; no 64-frame coefficient staircase.',
        'OTHER BUSES: unmodified Beta 7.5 processing and FM LFO behavior.',
        'UNCHANGED: USB, project sync, sample banks, boot/OTA, flash policy, sequencer/ARP.',
        'FX project settings are still not persisted. No DSP for delay/crusher/duck/repeat yet.',
        'Companion v0.14.8 accepts up to FM-1_757; update before any 758 installation.',
        'No new heap, samples, flash writes, or firmware install actions.',
        'Independent hardware listening/CPU test required.',
    ])+'\n')
    with zipfile.ZipFile(BUNDLE,'w',zipfile.ZIP_DEFLATED) as z:
        for p in [CANDIDATE,REPORT,PREFLIGHT,
                  BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',
                  source_path,parent.GENERATED/'bb71_stage_d.c',
                  parent.GENERATED/'bb721_arp_bridge.c',
                  parent.GENERATED/'bb72_project_sync.c',
                  parent.GENERATED/'bb71_project_format.h',
                  parent.GENERATED/'bb71g_gap_read.c']:
            if not p.is_file():raise SystemExit('STOP: missing audit file: '+str(p))
            z.write(p,p.name)
    print('REVIEW ONLY: '+str(CANDIDATE))
    print('UPLOAD FOR INDEPENDENT AUDIT: '+str(BUNDLE))
if __name__=='__main__':main()
