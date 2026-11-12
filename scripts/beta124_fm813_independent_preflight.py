#!/usr/bin/env python3
"""Independent FM813 DRUM APP-TAIL FWSC preflight — NEVER FLASH.

Re-open the actual completed UFW/JLFS candidate, ensure BBD1 lives
EXACTLY at 0x5A000..0x91FFF inside app.bin's CRC-covered data, all 16
original ROM drums remain in the newly linked program for fallback,
OEM boot/CFG/VM and all non-flash UFW entries are byte-identical to
owner-proven FM812. Detect errors before considering any physical trial.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"
CANDIDATE=OUT/"BBOY_Beta_1_2_4_FM-1_813_DRUM_APP_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT=OUT/"Beta124_FM813_App_Drum_Review_Report.json"
LINKED=OUT/"StageBK9_FM808_APP_LINK_ONLY.bin"
SOURCE=OUT/"BBOY_Beta_1_2_4_FM813_DRUM_APP_READONLY_SOURCE_ONLY.c"
FM812=ROOT/"hardware/ac791n/build/beta123_dx7_bass_nor/BBOY_Beta_1_2_3_FM-1_812_DX7_BASS_NOR_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
FM812_SHA="e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa"
APP=0x4120
CFG=0x920dc
BANK_START=0x5a000
BANK_END=0x92000
BANK_BYTES=229376
MAX_LINKED=343776
MARKER=b"B124-FM813-DRUM-APP-TAIL-READONLY-ROM-FALLBACK"
def need(cond,msg):
    if not cond:raise RuntimeError("STOP independent FM813 preflight: "+msg)
def sha(b):return hashlib.sha256(b).hexdigest()

def verify_original_drum_declarations(source, symbols):
    """Independently verify the 16 original ROM declarations still exist.

    Never count substring appearances like BB_DRUM_KICK[, which also
    legitimately appears in _Static_assert(sizeof(...[0])) statements.
    Count unique declarations and their exact original array lengths.
    The separate linked-ROM audio verification below checks each sample's
    actual bytes, not just its symbol.
    """
    import re
    for symbol,length in symbols:
        declaration=(rb"(?m)^static const uint8_t "+re.escape(symbol.encode("ascii"))+
                     rb"\[([0-9]+)\]\s*=\s*\{")
        found=list(re.finditer(declaration,source))
        need(len(found)==1,
             "original ROM drum declaration absent/duplicated: "+symbol+
             " (found "+str(len(found))+")")
        need(int(found[0].group(1))==length,
             "original ROM drum declared length changed: "+symbol)
    need(source.count(b'#include "beta124_app_drum_bridge.c"')==1,
         "BBD1 boot bridge include missing/duplicated")
    need(source.count(b"b124_drum_boot_mount();")==1,
         "BBD1 boot mount call missing/duplicated")
    need(source.count(b"static const uint8_t *BB_SAMPLE_DATA[")==1 and
         source.count(b"static uint32_t BB_SAMPLE_LENGTH[")==1,
         "mutable drum playback pointer/length tables missing")
    return True


def check(root=ROOT):
    root=Path(root).resolve()
    sys.path.insert(0,str(root/"scripts"))
    sys.path.insert(0,str(root/"companion"))
    import stageaz_fwsc as fw
    import stagebe_package as be
    import bboy_beta124_drum_bank as drums
    p=root/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"
    candidate=p/CANDIDATE.name
    parent=root/"hardware/ac791n/build/beta123_dx7_bass_nor"/FM812.name
    reportfile=p/REPORT.name
    linkedfile=p/LINKED.name
    src=p/SOURCE.name
    for f in (candidate,parent,reportfile,linkedfile,src):
        need(f.is_file() and not f.is_symlink(),"missing/symlinked source: "+str(f))
    report=json.loads(reportfile.read_text())
    need(report.get("status")=="INDEPENDENT JLFS/UFW REVIEW PACKAGE; DO NOT FLASH" and
         report.get("flash_approved") is False and
         report.get("device_access") is False and
         report.get("runtime_drum_write_enabled") is False and
         report.get("fallback_rom_drums_retained") is True,
         "review report not source/firmware safe")
    oldfw=parent.read_bytes()
    newfw=candidate.read_bytes()
    need(sha(oldfw)==FM812_SHA==report.get("parent_fm812_sha256"),
         "original working FM812 recovery FWSC mismatch")
    need(sha(newfw)==report.get("fwsc_sha256"),
         "review candidate SHA disagrees with preflight report")
    logical_old,items=fw.parse(oldfw,"FM-1_812")
    logical_new,other=fw.parse(newfw,"FM-1_813")
    need(len(newfw)==len(oldfw) and
         [p["raw"] for p in other[1:]]==[p["raw"] for p in items[1:]],
         "UFW length or protected non-flash member changed")
    old=fw.decrypt_flash(items[0]["raw"])
    new=fw.decrypt_flash(other[0]["raw"])
    need(len(new)==len(old)==0x93000,
         "original 0x93000 flash.bin envelope changed")
    need(new[:0x4000]==old[:0x4000] and new[CFG:]==old[CFG:],
         "manufacturer bootloader, CFG, VM or NOR tails changed")
    rows_old=be.section_rows(old)
    rows_new=be.section_rows(new)
    need(rows_new.keys()==rows_old.keys() and
         (be.APP,be.APP_LEN,be.CFG)==(APP,581564,CFG),
         "JLFS app geometry changed")
    for k in rows_old:
        for field in ("name","offset","length","attr"):
            need(rows_old[k][field]==rows_new[k][field],
                 "JLFS member changed geometry: "+k+"."+field)
    app=new[APP:CFG]
    need(fw.crc(app)==rows_new["app"]["data_crc"] and
         fw.crc(new[0x4020:CFG+be.CFG_LEN])==rows_new["area"]["data_crc"],
         "app.bin or enclosing area JLFS CRC failed")
    image=new[BANK_START:BANK_END]
    need(len(image)==BANK_BYTES and drums.TOTAL_BYTES==BANK_BYTES and
         sha(image)==report.get("drum_bank_sha256"),
         "app-tail BBD1 byte mismatch")
    meta=drums.inspect_image(image)
    need(len(meta["pads"])==16,
         "BBD1 bank did not validate all 16 pads")
    linked=linkedfile.read_bytes()
    need(0<len(linked)<=MAX_LINKED and len(linked)%4==0 and
         sha(linked)==report.get("linked_sha256") and
         linked.count(MARKER)==1 and linked.count(b"FM-1_994")==2,
         "actual linked firmware or safety marker invalid")
    source=src.read_bytes()
    verify_original_drum_declarations(
        source,zip(drums.SOURCE_SYMBOLS,drums.ORIGINAL_LENGTHS))
    need(new[APP:APP+len(linked)]==
         linked.replace(b"FM-1_994",b"FM-1_813"),
         "firmware app does not match actual native linked program")
    need(app[len(linked):BANK_START-APP]==
         b"\xff"*(BANK_START-APP-len(linked)) and
         new[BANK_END:CFG]==b"\xff"*(CFG-BANK_END),
         "non-FF gap/bank tail or insufficient code reserve")
    original=drums.canonical_samples(root/"hardware/ac791n/reference/FM793_verified_source.c")
    for i,raw in enumerate(original.samples):
        need(linked.count(raw)==1,
             "fallback original ROM drum absent/duplicated voice "+str(i))
    allowed_header={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    need(all(k in allowed_header or APP<=k<CFG
             for k,(a,b) in enumerate(zip(old,new)) if a!=b),
         "unexpected protected flash mutation")
    print("PASS INDEPENDENT FM813 APP-TAIL REVIEW PREFLIGHT")
    print("FM812 parent:",sha(oldfw))
    print("FM813 review:",sha(newfw))
    print("Native app bytes:",len(linked),"max:",MAX_LINKED)
    print("BBD1 bank: physical 0x5A000..0x91FFF, 56 sectors")
    print("15+1 original ROM fallback sounds preserved:",len(original.samples))
    print("Static BBD1 image SHA256:",sha(image))
    print("Original JLFS geometry + boot/CFG/VM/UFW members preserved")
    print("WARNING: Any live drum rewrite would invalidate app.bin CRC16.")
    print("NOT FLASH APPROVED, NO USB/NOR DEVICE ACCESS")
    return report

def main():
    try:
        check()
        return 0
    except (RuntimeError,ValueError,ImportError,KeyError,OSError) as e:
        print("STOP FM813 PRE-FLIGHT:",e,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
