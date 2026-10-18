#!/usr/bin/env python3
"""Build review-only FM-1_764 DUCK-only first stage from audited FM-1_763.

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
import beta76_crusher_insert_controls as crush
import beta761_crush_level_controls as levelfix
import beta762_navigation_gate_controls as nav
import beta77_delay_controls as delay
import beta78_beat_repeat_controls as repeat
import beta79a_duck_controls as comp

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_764'
PIN_754=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'
PIN_755=ROOT/'hardware/ac791n/baselines/bboy_fm755_source.c'
PIN_756=ROOT/'hardware/ac791n/baselines/bboy_fm756_source.c'
PIN_757=ROOT/'hardware/ac791n/baselines/bboy_fm757_source.c'
PIN_758=ROOT/'hardware/ac791n/baselines/bboy_fm758_source.c'
PIN_759=ROOT/'hardware/ac791n/baselines/bboy_fm759_source.c'
PIN_760=ROOT/'hardware/ac791n/baselines/bboy_fm760_source.c'
PIN_761=ROOT/'hardware/ac791n/baselines/bboy_fm761_source.c'
PIN_762=ROOT/'hardware/ac791n/baselines/bboy_fm762_source.c'
PIN_763=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
CANDIDATE=BUILD/f'FM1_BBoy_Beta79A_Duck_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta79A_Duck_Review_Bundle.zip'
REPORT=BUILD/'Beta79A_Duck_Build_Report.txt'
PREFLIGHT=BUILD/'Beta79A_Duck_Preflight.txt'

def sha(value):return hashlib.sha256(value).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    for path,expected in ((PIN_754,ui.PARENT_SHA),(PIN_755,duck.PARENT_SHA),(PIN_756,fx.PARENT_SHA),(PIN_757,fix.PARENT_SHA),(PIN_758,crush.PARENT_SHA),(PIN_759,levelfix.PARENT_SHA),(PIN_760,nav.PARENT_SHA),(PIN_761,delay.PARENT_SHA),(PIN_762,repeat.PARENT_SHA),(PIN_763,comp.PARENT_SHA)):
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
        if fix.shadow(src758)!=src757 or crush.sha(src758)!=crush.PARENT_SHA or src758!=PIN_758.read_text():
            raise SystemExit('STOP: 758 source differs from independently audited parent')
        src759=crush.patch(src758)
        if crush.shadow(src759)!=src758:
            raise SystemExit('STOP: 759 not exactly reversible to 758')
        if levelfix.sha(src759)!=levelfix.PARENT_SHA or src759!=PIN_759.read_text():
            raise SystemExit('STOP: 759 source differs from independently audited parent')
        src760=levelfix.patch(src759)
        if levelfix.shadow(src760)!=src759 or src760!=PIN_760.read_text():
            raise SystemExit('STOP: 760 not reversible to exact audited 759')
        src761=nav.patch(src760)
        if nav.shadow(src761)!=src760:
            raise SystemExit('STOP: 761 navigation edit is not reversible to 760')
        if delay.sha(src761)!=delay.PARENT_SHA or src761!=PIN_761.read_text():
            raise SystemExit('STOP: 761 source differs from hardware-tested audited parent')
        src762=delay.patch(src761)
        if delay.shadow(src762)!=src761 or src762!=PIN_762.read_text():
            raise SystemExit('STOP: generated 762 differs from independently audited baseline')
        src763=repeat.patch(src762)
        if repeat.shadow(src763)!=src762 or src763!=PIN_763.read_text():
            raise SystemExit('STOP: 763 does not match hardware-tested pinned source')
        src764=comp.patch(src763)
        if comp.shadow(src764)!=src763:
            raise SystemExit('STOP: 764 stage A duck cannot reverse to pinned 763')
        p.write_text(src764)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_764(bridge_stripped):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected legacy bridge-stripped source')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        src754=ui.shadow(duck.shadow(fx.shadow(fix.shadow(crush.shadow(levelfix.shadow(nav.shadow(delay.shadow(repeat.shadow(comp.shadow(full))))))))))
        if src754.count(bridge)!=1:raise ValueError('STOP: legacy 721 bridge is missing')
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            src754.replace(bridge,'',1),workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_764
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
    if not produced.is_file():raise SystemExit('STOP: linked FM-1_764 not produced')
    source_path=parent.GENERATED/'bboy_beta43.c'
    src=source_path.read_text()
    if comp.shadow(src)!=PIN_763.read_text() or repeat.shadow(comp.shadow(src))!=PIN_762.read_text():
        raise SystemExit('STOP: linked source not reversible to exact audited 763/762')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (comp.MARKER,repeat.MARKER,delay.MARKER,nav.MARKER,levelfix.MARKER,crush.MARKER,fix.MARKER,fx.MARKER,duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:raise SystemExit('STOP: linked marker missing/duplicated: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    REPORT.write_text('\n'.join([
        'B-BOY BETA 7.9A / FM-1_764 - PAD-TRIGGERED DUCKING STAGE A (REVIEW ONLY)',
        'DO NOT FLASH until independent compiled firmware/stack/CPU/resource audit.',
        'PINNED FM-1_763 SOURCE SHA-256: '+comp.PARENT_SHA,
        'LINKED DUCK PROFILE: '+comp.PROFILE,
        'GENERATED FM-1_764 SOURCE SHA-256: '+comp.sha(src),
        'FWSC SHA-256: '+sha(CANDIDATE.read_bytes()),
        'NEW: audible six independent DUCK amounts; COMP DSP deliberately DEFERRED to a later build.',
        'COMP: master and channel compression controls remain UI-ONLY in this stage.',
        'GAIN: no makeup boost; approx 14 to 18dB peak duck according to profile; no 64-bit division.',
        'APP FOOTPRINT: 8-bit 64-sample control envelope; profile='+comp.PROFILE+'; guard unchanged.',
        'NEW: P01..P16 selected duck source uses original UI-to-drum map.',
        'NEW: both sequenced and live pad hits enter the same duck event path.',
        'NEW: GLO DUCK attack (0..250ms) and release (40..250ms).',
        'DUCK: linear envelope updated every 64 frames; no audio buffer allocated.',
        'BYPASS: DUCK 0 exactly preserves existing dry channel samples.',
        'FX ORDER: inserts -> DUCK -> FX1 send -> delay/beat repeat. No compressor DSP yet.',
        'UNCHANGED: beat repeat, delay, filter, crusher, LFO, ARP and mixer control layout.',
        'NO CHANGES: boot, OTA, A/B/C banks, USB, Project Sync, flash writes.',
        'APP GUARD: 16KB reserve remains mandatory; diagnostic reports exact resource figures on STOP.',
        'Companion v0.14.14 accepts through FM-1_763; extend allowlist for 764 before hardware test.',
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
