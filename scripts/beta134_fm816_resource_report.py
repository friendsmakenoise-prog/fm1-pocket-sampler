#!/usr/bin/env python3
"""Read-only FM816 resource/flash ownership report; never accesses hardware.

With no --review prints the *last independently audited* FM816 linked
bytes and known storage ownership. Optionally read the owner's
locally generated FM816 review JSON and verify its linked code/RAM
figures for a more recent source-vetted measurement.

NO MIDI, USB, FWSC creation, NOR erase/program, M-UPGRADE or full
flash dump. "Unallocated" != safe: every unsupported sector is LOCKED.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

FLASH_SIZE=0x100000
SECTOR=4096
APP_START=0x4120
BBD1_START=0x5A000
BBD1_END=0x92000
APP_END=0x920DC
REQUIRED_ROM_GAP=4096
REQUIRED_RAM_REMAINING=3072
LAST_VERIFIED_LINKED=345424
LAST_VERIFIED_RAM_FREE=3504

REGIONS=(
    ("boot_JLFS_app_CFG",0x00000,0x93000,"firmware & app-integrated BBD1",False),
    ("system_VM_boundary",0x93000,0x97000,"stock/OEM settings ownership",False),
    ("single_project_A_B_journal",0x97000,0x9B000,"existing protected 2x8KiB song journal",False),
    ("foreign_native_projects",0x9B000,0xA0000,"Sloop/foreign project/autosave",False),
    ("existing_sample_A_B_C",0xA0000,0xD9000,"3x 19-sector G711 one-copy slots",False),
    ("existing_DX7_Bass",0xD9000,0xDB000,"8KiB validated patch bank",False),
    ("other_OEM_VM_OTA_settings",0xDB000,FLASH_SIZE,"stock/OTA/settings and unknown",False),
)
class Stop(RuntimeError):pass

def need(ok,msg):
    if not ok:raise Stop("STOP FM816 headroom report: "+msg)

def check_regions():
    offset=0
    for name,start,end,purpose,authorized in REGIONS:
        need(start==offset and end>start and
             start%SECTOR==0 and end%SECTOR==0 and
             authorized is False,"flash region ownership map changed: "+name)
        offset=end
    need(offset==FLASH_SIZE,"1MiB flash ownership map incomplete")
    need(BBD1_END-BBD1_START==56*SECTOR and
         APP_START+LAST_VERIFIED_LINKED<=BBD1_START,
         "pinned BBD1 or historical FM816 native-code geometry invalid")
    return True

def audit(linked=LAST_VERIFIED_LINKED,ram_free=LAST_VERIFIED_RAM_FREE,
          *,source="pinned independently reviewed FM816 build (not live RAM)"):
    check_regions()
    need(type(linked) is int and 0<linked<BBD1_START-APP_START,
         "native code is not a valid linked byte count")
    need(type(ram_free) is int and 0<=ram_free<=98304,
         "remaining RAM is not a valid toolchain value")
    gap=BBD1_START-APP_START-linked
    return {
        "source":source,
        "firmware":"FM-1_816",
        "hardware_flash_bytes":FLASH_SIZE,
        "native_linked_app_bytes":linked,
        "app_to_BBD1_gap_bytes":gap,
        "required_gap_bytes":REQUIRED_ROM_GAP,
        "incremental_linked_code_above_required_gap_bytes":
            max(0,gap-REQUIRED_ROM_GAP),
        "static_ram_remaining_bytes":ram_free,
        "required_remaining_ram_bytes":REQUIRED_RAM_REMAINING,
        "ram_margin_above_minimum_bytes":max(0,ram_free-REQUIRED_RAM_REMAINING),
        "has_required_code_gap":gap>=REQUIRED_ROM_GAP,
        "has_required_ram_margin":ram_free>=REQUIRED_RAM_REMAINING,
        "BB_Drum_bank_bytes":BBD1_END-BBD1_START,
        "ABC_per_slot_audio_bytes":76800,
        "ABC_per_slot_rate_hz":14400,
        "ABC_per_slot_seconds":76800/14400,
        "DX7_Bass_bank_bytes":8192,
        "single_project_record_max_bytes":7616,
        "regions":[{
            "name":name,"start":hex(start),"end_exclusive":hex(end),
            "bytes":end-start,"sectors":(end-start)//SECTOR,
            "owner":purpose,"new_arbitrary_writes_approved":authorized
        } for name,start,end,purpose,authorized in REGIONS],
        "new_verified_general_audio_storage_bytes":0,
        "new_verified_multi_project_storage_bytes":0,
        "running_peak_cpu_load_measured":False,
        "running_peak_audio_RAM_measured":False,
        "live_NOR_sector_ownership_verified":False,
        "device_access":False,
        "physical_writes":False,
        "note":"A blank sector or a firmware app-to-bank code gap is not available "
               "writable sample/project capacity.",
    }

def audit_local_report(path):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),
         "local FM816 linker report not found")
    obj=json.loads(path.read_text(encoding="utf-8"))
    need(type(obj) is dict and
         obj.get("firmware_identity")=="FM-1_816" and
         obj.get("flash_approved") is False and
         obj.get("device_access") is False,
         "unrecognised/unsafe FM816 review report metadata")
    linked=obj.get("native_app_bytes")
    ram=obj.get("ram_remaining")
    need(type(linked) is int and type(ram) is int,
         "report has no ACTUAL JieLi linked code/RAM numbers")
    report=audit(linked,ram,source="local JieLi linked review report: "+str(path))
    need(obj.get("firmware_app_gap_bytes")==report["app_to_BBD1_gap_bytes"],
         "linked program/BBD1 gap does not match independent calculation")
    return report

def main(args=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--review",type=Path,
       help="optional local Beta126_FM816_Experimental_Drum_Writer_Review.json")
    cli.add_argument("--json",action="store_true")
    opts=cli.parse_args(args)
    try:
        info=audit_local_report(opts.review) if opts.review else audit()
        if opts.json:
            print(json.dumps(info,indent=2,sort_keys=True))
        else:
            print("FM816 READ-ONLY RESOURCE REPORT")
            print("Source:",info["source"])
            print("Native linked application:",info["native_linked_app_bytes"],"bytes")
            print("Code-to-drum gap:",info["app_to_BBD1_gap_bytes"],"bytes")
            print("Additional code above existing 4KiB reserve:",
                  info["incremental_linked_code_above_required_gap_bytes"],"bytes")
            print("Free linked static RAM:",info["static_ram_remaining_bytes"],"bytes")
            print("Additional RAM above existing 3KiB reserve:",
                  info["ram_margin_above_minimum_bytes"],"bytes")
            print("Three phrase slots: 76800 bytes at 14400 Hz =",
                  round(info["ABC_per_slot_seconds"],3),"sec EACH")
            print("Drum bank:",info["BB_Drum_bank_bytes"],"bytes; existing fixed layout")
            print("Known new writable sound/project storage: 0 bytes AUTHORISED")
            for row in info["regions"]:
                print(row["start"],"..",row["end_exclusive"],"exclusive:",
                      row["sectors"],"sectors",row["name"],"| LOCKED for new writes")
            print("WARNING: linker free RAM != realtime RAM/stack headroom.")
            print("WARNING: blank OEM/VM sectors do NOT grant ownership.")
            print("NO MIDI / NO USB / NO NOR / NO M-UPGRADE / NO WRITES")
        return 0
    except (Stop,OSError,ValueError,KeyError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
