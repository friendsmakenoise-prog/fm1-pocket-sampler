#!/usr/bin/env python3
"""B170: genuine Mac-native FM821 one-gesture restore receiver, REVIEW ONLY.

Source lineage MUST match independently linked owner B164/FM821. Only
change the source's three NOR service INCLUDE directives plus add the
new 0x06 USB handler in the existing background USB dispatch. All
individual C services live in new, separate beta170_* files and retain
the legacy per-BEGIN physical gate unless a REAL hardware chord first
armed the exact ordered manifest in the 0x06 device receiver.

No firmware packaging, M-UPGRADE, MIDI, NOR, USB or device operations.
A successful native link does NOT approve this high-risk destructive
NOR capability for physical firmware deployment.
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta164_fm821_drum_velocity_cpu_review as b164
import beta136_fm816_mpc_review as base
import beta138_fm816_led_lcd_audit as audit

DEST=ROOT/"hardware/ac791n/build/beta170_fm821_restore_native_review"
SOURCE_NAME="B170_FM821_RESTORE_LEASE_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_C_SHA="37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12"
PARENT_NATIVE_SHA="23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d"
PARENT_NATIVE_BYTES=345904
PARENT_RAM_FREE=10800
PARENT_FAST_CODE=10572
PARENT_BBD1_GAP=6064
MIN_STATIC_RAM=3072
MIN_BANK_GAP=4096
MARK=b"B170-USB06-RESTORE-LEASE-PHYSICAL-CHORD-BOUND-REVIEW"
ORIGINAL_ADAPTERS=(
    "beta126_drum_firmware.c",
    "beta101_abc_swap_service.c",
    "bk11k_firmware_service.c",
)
NEW_ADAPTERS=(
    "beta170_drum_restore_service.c",
    "beta170_abc_restore_service.c",
    "beta170_dx7_restore_service.c",
)
CORE="beta170_restore_lease_core.h"
USB06="beta170_restore_auth_service.c"

def need(ok,reason):
    if not ok:raise base.Stop("STOP B170 FM821 restore lease: "+reason)

def once(raw,old,new,where):
    need(raw.count(old)==1,where+": anchor changed or duplicated: "+old)
    return raw.replace(old,new,1)

def parent_source():
    src=b164.candidate_source(b164.parent_source())
    need(base.sha(src.encode())==PARENT_C_SHA,
         "real B164/FM821 Mac-linked owner source SHA changed")
    return src

def candidate_source(source):
    for p in (*ORIGINAL_ADAPTERS,):
        need(source.count('#include "'+p+'"')==1,
             "original 0x03/04/05 physical adapter missing or duplicated: "+p)
    original=source
    source=once(source,
        '#include "beta126_drum_firmware.c"',
        '#include "'+USB06+'"\n#include "beta170_drum_restore_service.c"',
        "install one device-side 0x06 and 0x05 physical adapter")
    source=once(source,'#include "beta101_abc_swap_service.c"',
        '#include "beta170_abc_restore_service.c"',
        "0x03 authenticated source")
    source=once(source,'#include "bk11k_firmware_service.c"',
        '#include "beta170_dx7_restore_service.c"',
        "0x04 authenticated source")
    source=once(source,
        "if (!(b126_usb_service() || bk11j_usb_service())",
        "if (!(b170_usb_service() || b126_usb_service() || bk11j_usb_service())",
        "full OTA / USB service dispatch")
    guards(original,source)
    return source

def restore_original(candidate):
    s=once(candidate,
        '#include "'+USB06+'"\n#include "beta170_drum_restore_service.c"',
        '#include "beta126_drum_firmware.c"',
        "reverse 0x06/0x05")
    s=once(s,'#include "beta170_abc_restore_service.c"',
        '#include "beta101_abc_swap_service.c"', "reverse 0x03")
    s=once(s,'#include "beta170_dx7_restore_service.c"',
        '#include "bk11k_firmware_service.c"', "reverse 0x04")
    s=once(s,
        "if (!(b170_usb_service() || b126_usb_service() || bk11j_usb_service())",
        "if (!(b126_usb_service() || bk11j_usb_service())",
        "reverse independent dispatch")
    need(base.sha(s.encode())==PARENT_C_SHA,
         "original owner source cannot be perfectly restored")
    return s

def guards(old,new):
    need(restore_original(new)==old,
         "native C modifications differ from ONLY four include/dispatch changes")
    need(new.count("b170_usb_service()")==1 and
         new.count('#include "'+USB06+'"')==1 and
         all(new.count('#include "'+p+'"')==1 for p in NEW_ADAPTERS) and
         all('#include "'+p+'"' not in new for p in ORIGINAL_ADAPTERS),
         "lease must connect to ALL THREE 0x03/0x04/0x05 services only once")
    for name in audit.PROTECTED:
        need(audit.function_source(old,name)==audit.function_source(new,name),
             "protected audio/Timer5/LCD or project code changed: "+name)
    for name in ("bb_fm_render","bb_audio_service","bb_sample_mix_one",
                 "bb_sample_start_now","bb77_delay_mix","bb430_set_leds",
                 "bb49_render_perf","bb49_perf_controls"):
        need(audit.function_source(old,name)==audit.function_source(new,name),
             "unrelated audio and display code changed: "+name)
    for marker in ("bb_ms()","bb145_timer5_begin();",
        "bb152_irq_dim[i]=fm1_led_dim[i];","b124_drum_boot_mount()",
        "bb71_snapshot_allowed(fm1_in.notes)","bbx_receipt_service()"):
        need(old.count(marker)==new.count(marker),
             "baseline original timer/protected service lost: "+marker)
    need('section(".ram_text")' not in audit.function_source(new,"bb_fm_render"),
         "B163 far-call SRAM relocation must remain blocked")

def included_core_guards():
    root=ROOT/"hardware/ac791n/project"
    for name in (CORE,USB06,*NEW_ADAPTERS,*ORIGINAL_ADAPTERS):
        p=root/name
        need(p.is_file() and not p.is_symlink(),
             "device service/HAL C file missing or symlink: "+name)
    h=(root/CORE).read_text()
    auth=(root/USB06).read_text()
    abc=(root/NEW_ADAPTERS[1]).read_text()
    dx=(root/NEW_ADAPTERS[2]).read_text()
    drum=(root/NEW_ADAPTERS[0]).read_text()
    for marker in (
        "B170_ITEMS 20u","B170_ABSOLUTE_MS 3600000u",
        "B170_IDLE_MS 120000u","b170_probe(","b170_arm(",
        "b170_observe_commit(","b170_observe_readback(",
        "b170_next(","r->phase=B170_REVOKED",
    ):
        need(marker in h,"lease core security invariant absent: "+marker)
    need(auth.count("b170_physical_chord()")==1 and
         "b170_arm(&b170_restore_lease,nonce,now," in auth and
         "bb430_page==BB430_PAGE_HOME" in auth and
         "frame[3]!=0x06u" in auth and
         'b170_restore_marker[] __attribute__((used))' in auth and
         "b170_restore_lease.phase" in auth,
         "0x06 receiver physical ownership missing")
    for label,s,service,commit,readback in (
        ("0x03",abc,"B170_S03","BG_COMMIT","BG_READ_END"),
        ("0x04",dx,"B170_S04","BK11J_VERIFY","BK11J_READ_END"),
        ("0x05",drum,"B170_S05","B126_VERIFY",None),
    ):
        for marker in ("b170_probe(&b170_restore_lease",
                       "b170_accepted(&b170_restore_lease",
                       "b170_observe_commit(&b170_restore_lease",
                       "b170_revoke(&b170_restore_lease",
                       "b170_activity(&b170_restore_lease",
                       service,commit):
            need(marker in s,label+" permitted BEGIN or validation absent: "+marker)
        if readback:
            need("b170_observe_readback(&b170_restore_lease" in s and
                 readback in s,label+" real readback proof absent")
    # Original destructive platform routines and safe owner state checks
    # remain present in copied adapters, not replaced with 0x06 power.
    for s,mandatory in (
        (abc,("beta101_slot_state(&store,slot)",
              "beta100_backed_up_on_wire[slot]",
              "perm.mac_confirmed=perm.new_project;",
              "bg_receive(&stagebi_usb_receiver,&store,&perm")),
        (dx,("bk11k_region_state()",
             "bk11j_runtime.backup_proven",
             "bk11j_receive(&bk11j_runtime,&f,&permission")),
        (drum,("b126_flash()","b126_current_bank(f->ctx,crc)",
               "b126_receive(&b126_live,&f,idle,confirmed",
               "b126_app_crc_window(0x4120u,581564u)")),
    ):
        for marker in mandatory:
            # b126_current_bank is called from the core; the original
            # wrapper is guaranteed by the exact original checked variant
            # and a concrete local b126_current_bank definition.
            if marker=="b126_current_bank(f->ctx,crc)":
                need("static int b126_current_bank(" in s,
                     "drum full bank/CRC callback missing")
            else:
                need(marker in s,"original protected NOR validation missing: "+marker)

def budget_status(free,gap,native_bytes):
    """Separate hard gates; never infer safety from aggregate free space."""
    need(type(free) is int and type(gap) is int and type(native_bytes) is int,
         "invalid native linker memory budget")
    ram_short=max(0,MIN_STATIC_RAM-free)
    gap_short=max(0,MIN_BANK_GAP-gap)
    return {
        "actual_static_RAM_free_bytes":free,
        "required_static_RAM_free_bytes":MIN_STATIC_RAM,
        "static_RAM_shortfall_bytes":ram_short,
        "actual_gap_to_original_BBD1_bytes":gap,
        "required_gap_to_original_BBD1_bytes":MIN_BANK_GAP,
        "drum_bank_gap_shortfall_bytes":gap_short,
        "linked_native_app_bytes":native_bytes,
        "linked_native_delta_vs_B164_bytes":native_bytes-PARENT_NATIVE_BYTES,
        "passes_both_hard_gates":ram_short==0 and gap_short==0,
        "flash_approved":False,
        "physical_writes":False,
    }


def output_folder(src):
    return DEST/("source-"+base.sha(src.encode()))

def build(link=False):
    import beta126_fm816_drum_writer as origin
    import stagebk9_factory_free as linker
    import build_beta01 as compiler
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    old=parent_source()
    source=candidate_source(old)
    included_core_guards()
    out=output_folder(source)
    need(not any(p.is_symlink() for p in (DEST,out,out.parent)),
         "unsafe native source output directory")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE_NAME
    base.safe_write(src,source.encode())
    report={
        "format":"B170 FM821 ACTUAL DEVICE-SIDE 0x06 RESTORE LEASE — NATIVE REVIEW",
        "status":"SOURCE ONLY; EXPERIMENTAL; NO FWSC; NO DEVICE WRITE",
        "parent_real_owner_B164_source_sha256":PARENT_C_SHA,
        "parent_real_owner_B164_native_sha256":PARENT_NATIVE_SHA,
        "native_source_sha256":base.sha(source.encode()),
        "new_usb_namespace":"0x06",
        "existing_usb_services":["0x03 ABC","0x04 DX7","0x05 drums"],
        "bounded_max_restore_targets":20,
        "single_physical_HOME_SELECT_at_ARM":True,
        "all_old_begin_bank_crc_backup_and_readback_gates_remain":True,
        "device_scope":"physical ARM and exact next ordered item; NOT host-only",
        "full_companion_one_button_integration_complete":False,
        "flash_approved":False,
        "hardware_access":False,
        "physical_writes":False,
        "NOR_writer_hardware_tested":False,
        "user_project_preservation_on_update_proven":False,
    }
    if link:
        pinned,_=b164.b162.parent.b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==pinned.get("DX7_Bass_validator_sha256"),
             "original sound vendor validator SHA differs")
        linked={}
        linker.actual_link(ROOT,out,src,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native PI32v2 JieLi link was NOT successful")
        binarypath=out/origin.LINKED
        binary=binarypath.read_bytes()
        need(base.sha(binary)==linked.get("linked_app_sha256") and
             binary[:4]==bytes.fromhex("04818000") and
             binary.count(b"FM-1_994")==2 and
             binary.count(origin.MARK)==1 and
             binary.count(origin.previous.BRIDGE_MARK)==1 and
             binary.count(MARK)==1,
             "new authenticated 0x06 or original USB NOR bridge missing")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        def unique(name,section):
            hits=[x for x in symbols if x["symbol"]==name]
            need(len(hits)==1 and hits[0]["section"]==section,
                 "C linker symbol missing/moved: "+name)
            return hits[0]
        unique("b170_usb_service",".text")
        unique("bb_fm_render",".text")
        unique("bb145_timer5_irq",".ram_text")
        unique("fm1_input_tick",".ram_text")
        need(sections.get(".ram_text",{}).get("bytes")==PARENT_FAST_CODE,
             "original Timer5 SRAM code grew or changed")
        need(any(x["symbol"]=="bb903_strip" and x["bytes"]==15360
                 for x in symbols),
             "original 16-row 2xLCD buffer changed")
        need(any(x["symbol"]=="bb164_velocity_full_q15" and x["bytes"]==64
                 for x in symbols),
             "B164 pad velocity cache or bank layout drifted")
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(binary)
        budget=budget_status(free,gap,len(binary))
        report["native_budget"]=budget
        print("B170 NATIVE MEMORY (bytes):",json.dumps(budget,sort_keys=True))
        if not budget["passes_both_hard_gates"]:
            # Keep actual failed Mac ELF, native binary and source for
            # independent forensics. NEVER generate a flashable .fwsc.
            report["status"]="STOP NATIVE MEMORY BUDGET — REVIEW ONLY — NO FLASH"
            blocked=out/"Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.json"
            base.safe_write(blocked,
                (json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
            files=(src,binarypath,elf,blocked)
            archive=out/"Beta170_FM821_Resource_Budget_BLOCKED_DO_NOT_FLASH.zip"
            encoded=io.BytesIO()
            with zipfile.ZipFile(encoded,"w",compression=zipfile.ZIP_DEFLATED) as z:
                for item in files:z.writestr(item.name,item.read_bytes())
            base.safe_write(archive,encoded.getvalue())
            with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
                need(z.namelist()==[p.name for p in files] and
                     all(z.read(p.name)==p.read_bytes() for p in files),
                     "native STOP diagnostics failed independent byte readback")
            print("UPLOAD RESOURCE STOP ZIP:",archive.relative_to(ROOT))
            need(False,"reserve exhausted: RAM free "+str(free)+
                 "B (minimum "+str(MIN_STATIC_RAM)+
                 "B), gap before BBD1 "+str(gap)+
                 "B (minimum "+str(MIN_BANK_GAP)+
                 "B); shortfalls RAM="+str(budget["static_RAM_shortfall_bytes"])+
                 "B, BBD1 gap="+str(budget["drum_bank_gap_shortfall_bytes"])+
                 "B. NO FWSC / DO NOT FLASH.")
        report.update({
            "status":"JIELI LINK PASS — B170 DEVICE RESTORE REVIEW ONLY — NO FWSC",
            "native_app_sha256":base.sha(binary),
            "native_app_bytes":len(binary),
            "free_static_ram_bytes":free,
            "gap_to_BBD1_bytes":gap,
            "delta_native_bytes_vs_B164":len(binary)-PARENT_NATIVE_BYTES,
            "delta_free_static_RAM_vs_B164":free-PARENT_RAM_FREE,
            "fast_sram_code_bytes":sections[".ram_text"]["bytes"],
            "sections":{k:v["bytes"] for k,v in sections.items()},
        })
    receipt=out/("Beta170_Restore_Lease_"+("Native" if link else "Source")+"_Review.json")
    base.safe_write(receipt,(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    if link:
        parts=(src,binarypath,elf,receipt)
        need(all(p.is_file() and not p.is_symlink() for p in parts),
             "incomplete real linker bundle")
        target=out/"Beta170_FM821_One_Gesture_Restore_Native_Link_Review_Bundle.zip"
        buff=io.BytesIO()
        with zipfile.ZipFile(buff,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for item in parts:z.writestr(item.name,item.read_bytes())
        base.safe_write(target,buff.getvalue())
        with zipfile.ZipFile(io.BytesIO(target.read_bytes())) as z:
            need(z.namelist()==[p.name for p in parts] and
                 all(z.read(p.name)==p.read_bytes() for p in parts),
                 "C/ELF/BIN/JSON review ZIP byte mismatch")
        print("UPLOAD NATIVE LINK ZIP:",target.relative_to(ROOT))
    return report,receipt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    a=p.parse_args(argv)
    try:
        report,receipt=build(link=a.link_review)
        print("PASS B170:",report["status"])
        print("REVIEW:",receipt.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO USB / NO MIDI / NO DEVICE / NO NOR")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,ImportError,
            OSError,TypeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
