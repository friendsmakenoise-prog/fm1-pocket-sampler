#!/usr/bin/env python3
"""Build review-only FM-1_772 legacy NOR-gap-free profile from FM-1_771.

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
import beta85_perftrim_controls as perf
import beta86_gaptrim_controls as gaptrim

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware/ac791n/build'
TARGET='FM-1_772'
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
PIN_770=ROOT/'hardware/ac791n/baselines/bboy_fm770_source.c'
PIN_771=ROOT/'hardware/ac791n/baselines/bboy_fm771_source.c'
CANDIDATE=BUILD/f'FM1_BBoy_Beta86_GapTrim_{TARGET}_REVIEW_ONLY.fwsc'
BUNDLE=BUILD/'Beta86_GapTrim_Review_Bundle.zip'
REPORT=BUILD/'Beta86_GapTrim_Build_Report.txt'
PREFLIGHT=BUILD/'Beta86_GapTrim_Preflight.txt'

def sha(value):return hashlib.sha256(value).hexdigest()

def main():
    BUILD.mkdir(parents=True,exist_ok=True)
    for path,expected in ((PIN_771,gaptrim.PARENT_SHA),(PIN_770,perf.PARENT_SHA),(PIN_769,midi.PARENT_SHA),(PIN_768,font.PARENT_SHA),(PIN_767,reclaim.PARENT_SHA),(PIN_766,opt81.PARENT_SHA),(PIN_765,opt.PARENT_SHA),(PIN_754,ui.PARENT_SHA),(PIN_755,duck.PARENT_SHA),(PIN_756,fx.PARENT_SHA),(PIN_757,fix.PARENT_SHA),(PIN_758,crush.PARENT_SHA),(PIN_759,levelfix.PARENT_SHA),(PIN_760,nav.PARENT_SHA),(PIN_761,delay.PARENT_SHA),(PIN_762,repeat.PARENT_SHA),(PIN_763,bass.PARENT_SHA)):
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
        if midi.shadow(src770)!=src769 or src770!=PIN_770.read_text():
            raise SystemExit('STOP: generated 770 source differs from independent audit')
        src771=perf.patch(src770)
        if perf.shadow(src771)!=src770 or src771!=PIN_771.read_text():
            raise SystemExit('STOP: pinned FM-1_771 source mismatch')
        src772=gaptrim.patch_main(src771)
        if gaptrim.shadow_main(src772)!=src771:
            raise SystemExit('STOP: NOR performance profile source not reversible')
        gap_path=parent.GENERATED/'bb71g_gap_read.c'
        parent_gap=gap_path.read_text()
        new_gap=gaptrim.patch_gap(parent_gap)
        if gaptrim.shadow_gap(new_gap)!=parent_gap:
            raise SystemExit('STOP: NOR gap service not reversible')
        gap_path.write_text(new_gap)
        p.write_text(src772)
        hashes['bboy_beta43.c']=sha(p.read_bytes())
        hashes['bb71g_gap_read.c']=sha(gap_path.read_bytes())
        return hashes
    def shadow_766(bridge_stripped):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        if bridge in bridge_stripped or bridge_stripped.count(anchor)!=1:
            raise ValueError('STOP: unexpected legacy bridge-stripped source')
        full=bridge_stripped.replace(anchor,bridge+anchor,1)
        full=opt81.shadow(reclaim.shadow(font.shadow(midi.shadow(perf.shadow(gaptrim.shadow_main(full))))))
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
    if not produced.is_file():raise SystemExit('STOP: linked FM-1_772 not produced')
    source_path=parent.GENERATED/'bboy_beta43.c'
    src=source_path.read_text()
    parent771=gaptrim.shadow_main(src)
    if parent771!=PIN_771.read_text() or perf.shadow(parent771)!=PIN_770.read_text() or midi.shadow(perf.shadow(parent771))!=PIN_769.read_text() or font.shadow(midi.shadow(perf.shadow(parent771)))!=PIN_768.read_text() or reclaim.shadow(font.shadow(midi.shadow(perf.shadow(parent771))))!=PIN_767.read_text():
        raise SystemExit('STOP: linked source not reversible to audited 771/770/769/768/767')
    compiled_gap=(parent.GENERATED/'bb71g_gap_read.c').read_text()
    if gaptrim.shadow_gap(compiled_gap)!=(parent.PROJECT/'bb71g_gap_read.c').read_text():
        raise SystemExit('STOP: linked NOR source not reversible to original Stage G')
    from beta71_stage_d_finalize import inspect
    _,entries,region,jlfs,app=inspect(produced.read_bytes(),TARGET)
    for marker in (repeat.MARKER,delay.MARKER,nav.MARKER,levelfix.MARKER,crush.MARKER,fix.MARKER,fx.MARKER,duck.MARKER,ui.MARKER,drum.MARKER,workflow.MARKER,
                   'BBOY COMPLETE MUSICAL ARP 721'):
        if app.count(marker.encode())!=1:raise SystemExit('STOP: linked marker missing/duplicated: '+marker)
    if app.count(b'BBOY GAP READONLY 71 STAGE G')!=1:
        raise SystemExit('STOP: Stage G audit marker not linked')
    CANDIDATE.write_bytes(produced.read_bytes())
    REPORT.write_text('\n'.join([
        'B-BOY BETA 8.6 / FM-1_772 — NOR GAP DIAGNOSTIC TRIM (REVIEW ONLY)',
        'NO FLASH APPROVAL: independent FWSC audit and hardware tests required.',
        'Pinned FM-1_771 SHA256: '+gaptrim.PARENT_SHA,
        'Generated FM-1_772 source SHA256: '+gaptrim.sha(src),
        'Generated NOR service SHA256: '+gaptrim.sha(compiled_gap),
        'FWSC SHA256: '+sha(CANDIDATE.read_bytes()),
        'ONLY CHANGE: performance guard stubs out 0x05 legacy 16KiB NOR-gap backup request.',
        'ALREADY RETIRED: 0x02/0x03/0x04 legacy flash probes in inherited FM-1_771.',
        'PRESERVED: GET_CAPS 0x01, identity, RAM Project Sync 0x10..0x15, OTA/recovery, protected flash-write gates.',
        'PRESERVED: 3 x ROM A/B/C, all DSP, LCD, sequencers, delay, beat repeat and firmware recovery.',
        'LEGACY TOOL TRADEOFF: 0x05 gap backup unavailable in FM-1_772; use FM-1_770 for old flash surveys.',
        'Both modified sources reverse byte-for-byte to audited FM-1_771 and Stage G respectively.',
        'Original memory limits must remain unchanged; report CPU load only from hardware.',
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
