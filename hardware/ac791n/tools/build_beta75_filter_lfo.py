#!/usr/bin/env python3
"""Build review-only FM-1_757 DSP filter from exact FM-1_756 audit source.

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

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_757'
PIN_754=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'
PIN_755=ROOT/'hardware/ac791n/baselines/bboy_fm755_source.c'
PIN_756=ROOT/'hardware/ac791n/baselines/bboy_fm756_source.c'
CANDIDATE=BUILD/f'FM1_BBoy_Beta75_FilterLfo_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta75_FilterLfo_Review_Bundle.zip'
REPORT=BUILD/'Beta75_FilterLfo_Build_Report.txt'
PREFLIGHT=BUILD/'Beta75_FilterLfo_Preflight.txt'

def sha(value):return hashlib.sha256(value).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    for path,expected in ((PIN_754,ui.PARENT_SHA),(PIN_755,duck.PARENT_SHA),(PIN_756,fx.PARENT_SHA)):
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
        if fx.shadow(src757)!=src756:
            raise SystemExit('STOP: 757 not exactly reversible to 756')
        p.write_text(src757)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_757(bridge_stripped):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected legacy bridge-stripped source')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        src754=ui.shadow(duck.shadow(fx.shadow(full)))
        if src754.count(bridge)!=1:raise ValueError('STOP: legacy 721 bridge is missing')
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            src754.replace(bridge,'',1),workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_757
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
    if not produced.is_file():raise SystemExit('STOP: linked FM-1_757 not produced')
    source_path=parent.GENERATED/'bboy_beta43.c'
    src=source_path.read_text()
    if fx.shadow(src)!=PIN_756.read_text():
        raise SystemExit('STOP: final compiler input not reversible to exact audited 756')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (fx.MARKER,duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:raise SystemExit('STOP: linked marker missing/duplicated: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    REPORT.write_text('\n'.join([
        'B-BOY BETA 7.5 / FM-1_757 - SIX-BUS FILTER + TWO LFO ROUTES (REVIEW ONLY)',
        'DO NOT FLASH until independent compiled binary and CPU/RAM audit',
        'PINNED FM-1_756 SOURCE SHA-256: '+fx.PARENT_SHA,
        'GENERATED FM-1_757 SOURCE SHA-256: '+fx.sha(src),
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'DSP: 6 independent LP/HP bus filters using fixed-point, 21-entry coefficient tables.',
        'DSP: bypass bit-identical; per-bus gain/mutes preserved; 32-sample-ish wet ramps.',
        'DSP: source drums summed before one filter, chop voices summed per A/B/C before filtering.',
        'LFO: FM/BASS filter routing on existing LFO ROUTE overlay via K3/K4.',
        'LFO: A/B sources, selected tempo waveform/depth, 64-frame coefficient update.',
        'NOT IMPLEMENTED: resonance, delay, crusher, compressor, duck, beat-repeat audio.',
        'NOT IMPLEMENTED: save/restore FX settings in the shared project format.',
        'NO change to project format, USB service, boot, OTA, flash permission, samples.',
        'Companion v0.14.7 recognises through FM-1_756 only; update prior to 757 use.',
        'Inherited all boot, OTA, RAM, bank, source-shadow, and project checks.',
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
