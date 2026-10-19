#!/usr/bin/env python3
"""Build review-only FM-1_770 shared legacy USB checksum finalisation from audited FM-1_769.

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
import beta79b_bass_gate_controls as bass
import beta80_display_controls as opt
import beta81_display_controls as opt81
import beta82_reclaim_controls as reclaim
import beta83_reclaim_controls as font
import beta84_reclaim_controls as midi

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_770'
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
PIN_765=ROOT/'hardware/ac791n/baselines/bboy_fm765_source.c'
PIN_766=ROOT/'hardware/ac791n/baselines/bboy_fm766_source.c'
PIN_767=ROOT/'hardware/ac791n/baselines/bboy_fm767_source.c'
PIN_768=ROOT/'hardware/ac791n/baselines/bboy_fm768_source.c'
PIN_769=ROOT/'hardware/ac791n/baselines/bboy_fm769_source.c'
CANDIDATE=BUILD/f'FM1_BBoy_Beta84_Reclaim_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta84_Reclaim_Review_Bundle.zip'
REPORT=BUILD/'Beta84_Reclaim_Build_Report.txt'
PREFLIGHT=BUILD/'Beta84_Reclaim_Preflight.txt'

def sha(value):return hashlib.sha256(value).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    for path,expected in ((PIN_769,midi.PARENT_SHA),(PIN_768,font.PARENT_SHA),(PIN_767,reclaim.PARENT_SHA),(PIN_766,opt81.PARENT_SHA),(PIN_765,opt.PARENT_SHA),(PIN_754,ui.PARENT_SHA),(PIN_755,duck.PARENT_SHA),(PIN_756,fx.PARENT_SHA),(PIN_757,fix.PARENT_SHA),(PIN_758,crush.PARENT_SHA),(PIN_759,levelfix.PARENT_SHA),(PIN_760,nav.PARENT_SHA),(PIN_761,delay.PARENT_SHA),(PIN_762,repeat.PARENT_SHA),(PIN_763,bass.PARENT_SHA)):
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
            raise SystemExit('STOP: 763 cannot be reversed to exact pinned 762')
        src765=bass.patch(src763)
        if bass.shadow(src765)!=src763:raise SystemExit('STOP: Bass fix reverse check failed')
        if src765!=PIN_765.read_text():raise SystemExit('STOP: generated FM-1_765 != pinned audited source')
        src766=opt.patch(src765)
        if opt.shadow(src766)!=src765:raise SystemExit('STOP: display optimisation not reversible')
        if src766!=PIN_766.read_text():raise SystemExit('STOP: linked FM-1_766 base differs from independent audit')
        src767=opt81.patch(src766)
        if opt81.shadow(src767)!=src766 or src767!=PIN_767.read_text():
            raise SystemExit('STOP: FM-1_767 differs from audited baseline')
        src768=reclaim.patch(src767)
        if reclaim.shadow(src768)!=src767:raise SystemExit('STOP: diagnostic dedup reverse failure')
        if src768!=PIN_768.read_text():raise SystemExit('STOP: FM-1_768 differs from audited generated source')
        src769=font.patch(src768)
        if font.shadow(src769)!=src768:raise SystemExit('STOP: font/format reverse mismatch')
        if src769!=PIN_769.read_text():raise SystemExit('STOP: FM-1_769 differs from audited generated source')
        src770=midi.patch(src769)
        if midi.shadow(src770)!=src769:raise SystemExit('STOP: USB wire reverse mismatch')
        p.write_text(src770)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        return hashes
    def shadow_766(bridge_stripped):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected legacy bridge-stripped source')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        full=opt81.shadow(reclaim.shadow(font.shadow(midi.shadow(full))))
        full=opt.shadow(full)
        src754=ui.shadow(duck.shadow(fx.shadow(fix.shadow(crush.shadow(levelfix.shadow(nav.shadow(delay.shadow(repeat.shadow(bass.shadow(full))))))))))
        if src754.count(bridge)!=1:raise ValueError('STOP: legacy 721 bridge is missing')
        return old_shadow(drum.inherited_shadow_after_bridge_strip(
            src754.replace(bridge,'',1),workflow.shadow_after_parent_bridge_strip))
    try:
        parent.regen=regenerate
        parent.sync.shadow_for_inherited=shadow_766
        parent.TARGET=TARGET
        # build_beta721_musical_sync defines its output paths inside main(),
        # NOT as parent module globals.  Leave that builder's output contract
        # untouched; save and restore its Beta721 review artifacts below.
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
    if not produced.is_file():raise SystemExit('STOP: linked FM-1_770 not produced')
    source_path=parent.GENERATED/'bboy_beta43.c'
    src=source_path.read_text()
    if midi.shadow(src)!=PIN_769.read_text() or font.shadow(midi.shadow(src))!=PIN_768.read_text() or reclaim.shadow(font.shadow(midi.shadow(src)))!=PIN_767.read_text():
        raise SystemExit('STOP: linked source not reversible to audited 767/766/765')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (repeat.MARKER,delay.MARKER,nav.MARKER,levelfix.MARKER,crush.MARKER,fix.MARKER,fx.MARKER,duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:raise SystemExit('STOP: linked marker missing/duplicated: '+marker)
    CANDIDATE.write_bytes(produced.read_bytes())
    REPORT.write_text('\n'.join([
        'B-BOY BETA 8.4 / FM-1_770 — LEGACY USB REPLY CODE SHARING (REVIEW ONLY)',
        'DO NOT FLASH: independent firmware and runtime hardware performance audit required.',
        'Pinned audited FM-1_769 source SHA256: '+midi.PARENT_SHA,
        'Generated FM-1_770 source SHA256: '+midi.sha(src),
        'FWSC SHA256: '+sha(CANDIDATE.read_bytes()),
        'Only changes: shared USB diagnostic checksum finalisation only.',
        'Unchanged: exact USB reply bytes, flash access permissions, LCD, audio DSP and sequencing.',
        'Protected: recovery, OTA, A/B/C ROM samples, Project Sync, storage and flash permissions.',
        'Memory limits unchanged. All actual resource limits enforced by inherited guarded build.',
        'Update Companion firmware recognition after independent FWSC audit, before hardware test.',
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
