#!/usr/bin/env python3
"""B178: FM821 ROM-light flash-ownership and recovery feasibility; READ ONLY.

Verifies owner native ZIPs, optionally inspects a complete *existing* FWSC,
two already-saved decrypted BBD1 backups, and simulates interrupted sector
writes in RAM. Produces JSON only. NEVER builds FWSC or accesses a device.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
FLASH=0x93000
BOOT_END=0x4000
APP_HEAD=0x4020
APP=0x4120
CFG=0x920dc
CFG_BYTES=383
APP_BYTES=581564
BANK=0x5a000
BANK_END=0x92000
BANK_BYTES=229376
SECTOR=4096
MIN_GAP=4096
MIN_RAM=3072
PINS={
"B176":("B176_FM821_SNAPSHOT_COLD_REVIEW_ONLY_DO_NOT_FLASH.c",
        "b3203dd6533f37059a6b08455bc0a308867ce9346312125c568c6abdc3d2e8e5",
        "8bdfb9d40028b46aef87f4655dc5da796c01226a1a9168fada638a141e5e1b72",
        "e1eeebe09601824a161f3ab42e48a453549daa3242847f509ebef47f08e989fb",
        347152),
"B177":("B177_FM821_ROM_LIGHT_REVIEW_ONLY_DO_NOT_FLASH.c",
        "77a71ab2601c631e24bc698f527519ae3946a305a58693182075df50b0b5c279",
        "f71b5eb2f4ebc138293394d0421d594abbab737239d9bdeaa8b819e1081d8392",
        "a965adb9ad55e15b76ffc8b355ecaf541cf50a94fdf7996a7d0af61009b3ee92",
        158656),
}
class Stop(ValueError):pass
def need(ok,why):
    if not ok:raise Stop("STOP B178 recovery: "+why)
def sha(v):return hashlib.sha256(v).hexdigest()
def crc(v):return binascii.crc_hqx(v,0)
def safe_read(path,max_size):
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink() and
         0<p.stat().st_size<=max_size,"missing/symlinked/oversize input: "+str(p))
    return p.read_bytes()

def layout():
    need(APP+APP_BYTES==CFG and
         BANK_END-BANK==BANK_BYTES==56*SECTOR and
         CFG+CFG_BYTES==0x9225b and
         APP<BANK<BANK_END<CFG<FLASH and
         BANK%SECTOR==BANK_END%SECTOR==0,
         "original JLFS/BBD1 physical ownership geometry drift")
    return {
        "flash_member_bytes":FLASH,
        "bootloader_window":[0,BOOT_END],
        "jlfs_descriptors":{"app_area":0x4000,"app":APP_HEAD,
                            "cfg":0x4040,"vm":0x4060},
        "app_crc_range":[APP,CFG],
        "bbd1_start":BANK,"bbd1_end_exclusive":BANK_END,
        "bbd1_bytes":BANK_BYTES,"bbd1_4KiB_sectors":56,
        "cfg_range":[CFG,CFG+CFG_BYTES],
        "tail_after_BBD1_bytes":CFG-BANK_END,
        "external_vm_descriptor_offset":FLASH,
        "BBD1_is_independent_of_bootloader_managed_app":False,
        "physical_flash_chip_identity_checked":False,
        "known_good_bootloader_rescue_proven":False,
    }

def native_review(path,build):
    expected=PINS[build]
    raw=safe_read(path,4_000_000)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        needed={expected[0],"StageBK9_FM808_APP_LINK_ONLY.bin",
                "StageBK9_FM808_REVIEW_ONLY.elf"}
        need(len(names)==4 and len(set(names))==4 and
             needed.issubset(names) and
             len([s for s in names if s.endswith(".json")])==1 and
             all(not s.startswith("/") and ".." not in Path(s).parts
                 and z.getinfo(s).file_size<=2_000_000 for s in names),
             build+" native ZIP unsafe or mismatched")
        src=z.read(expected[0])
        app=z.read("StageBK9_FM808_APP_LINK_ONLY.bin")
        elf=z.read("StageBK9_FM808_REVIEW_ONLY.elf")
        receipt=json.loads(z.read(next(s for s in names if s.endswith(".json"))))
    need((sha(src),sha(app),sha(elf),len(app))==expected[1:],
         build+" actual linked C/BIN/ELF SHA or size drift")
    need(app[:4]==bytes.fromhex("04818000") and elf[:4]==b"\x7fELF",
         build+" native headers invalid")
    budget=receipt.get("native_budget",{})
    need(receipt.get("native_source_sha256")==sha(src) and
         receipt.get("native_app_sha256")==sha(app) and
         receipt.get("native_app_bytes")==len(app) and
         budget.get("passes_both_hard_gates") is True and
         budget.get("required_gap_to_original_BBD1_bytes")==MIN_GAP and
         budget.get("required_static_RAM_free_bytes")==MIN_RAM and
         budget.get("actual_gap_to_original_BBD1_bytes")==BANK-APP-len(app) and
         receipt.get("flash_approved") is False and
         receipt.get("physical_writes") is False,
         build+" original hard reserves or read-only receipt invalid")
    return {
        "build":build,"actual_native_app_bytes":len(app),
        "app_sha256":sha(app),"source_sha256":sha(src),
        "gap_to_BBD1":budget["actual_gap_to_original_BBD1_bytes"],
        "static_RAM_free_bytes":budget["actual_static_RAM_free_bytes"],
        "full_firmware_package":False,"device_flash_readback_proven":False,
    }

def validated_bbd1(data):
    import beta125_crc_neutral_drum as neutral
    need(len(data)==BANK_BYTES and data[:4]==b"BBD1",
         "not an intact decrypted original 229376-byte BBD1")
    details=neutral.inspect_compatible(data)
    need(len(details["pads"])==16,"bank does not contain 16 validated pads")
    return {"sha256":sha(data),"pads":16,"bytes":len(data),
            "format":details.get("format","BBD1/BN25")}

def custom_copies(path_a=None,path_b=None):
    if path_a is None and path_b is None:
        return {"two_matching_files":False,"device_readback_verified":False,
                "installed_custom_bank_preserved":False,
                "reason":"No current-kit copies supplied; factory .bbdk is NOT a custom-kit backup"}
    need(path_a is not None and path_b is not None,
         "supply BOTH independently saved current BBD1 files")
    a=Path(path_a).expanduser()
    b=Path(path_b).expanduser()
    need(a.resolve()!=b.resolve(),"same BBD1 backup file twice")
    x=safe_read(a,BANK_BYTES);y=safe_read(b,BANK_BYTES)
    need(x==y,"two current BBD1 backups differ")
    info=validated_bbd1(x)
    return {"two_matching_files":True,"backup_BBD1":info,
            "device_readback_verified":False,
            "installed_custom_bank_preserved":False,
            "reason":"Two equal disk files cannot prove the current device contents or independent readback"}

def existing_fwsc(path,identity):
    import stageaz_fwsc as fw
    import stagebe_package as be
    need(isinstance(identity,str) and len(identity)==8 and
         identity.startswith("FM-1_"),"exact 8-character identity required")
    original=safe_read(path,4_000_000)
    _logical,parts=fw.parse(original,identity)
    need(len(parts)==8,"firmware must contain eight UFW members")
    plain=fw.decrypt_flash(parts[0]["raw"])
    rows=be.section_rows(plain)
    need(rows["app"]["offset"]==APP-BOOT_END and
         rows["app"]["length"]==APP_BYTES and
         rows["cfg"]["offset"]==CFG-BOOT_END and
         rows["cfg"]["length"]==CFG_BYTES and
         rows["vm"]["offset"]==FLASH and
         rows["vm"]["length"]==0x56000 and
         fw.crc(plain[APP:CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[APP_HEAD:CFG+CFG_BYTES])==rows["area"]["data_crc"],
         "exact FM821 JLFS descriptors or CRCs failed")
    data=plain[BANK:BANK_END]
    try:bank=validated_bbd1(data);valid=True
    except (Stop,ValueError,RuntimeError):
        bank={"sha256":sha(data)};valid=False
    return {"input_FWSC_identity":identity,"FWSC_sha256":sha(original),
            "boot_window_sha256":sha(plain[:BOOT_END]),
            "bbd1_sha256":sha(data),"bbd1_valid":valid,
            "bbd1_info":bank,
            "cfg_to_end_flash_member_sha256":sha(plain[CFG:FLASH]),
            "existing_device_matches_FWSC_unproven":True,
            "stock_bootloader_rescue_after_bad_app_CRC_proven":False}

def simulate_power_cut():
    """Synthetic validated BN25 one-pad CRC-neutral final state.
    The stock bootloader's ACTUAL behaviour is NOT represented/proven.
    """
    import bboy_beta124_drum_bank as drums
    import beta125_crc_neutral_drum as neutral
    kit=drums.Kit(tuple(bytes([i+1])*n for i,n in
                         enumerate(drums.ORIGINAL_LENGTHS)))
    off=BANK-APP
    original=bytearray(b"\xff"*APP_BYTES)
    original[off:off+BANK_BYTES]=drums.image_from_kit(kit)
    original=bytes(original)
    newkit=kit.replace_key(1,b"\x83"*len(kit.samples[drums.KEY_TO_VOICE[0]]),
                           "B178 TEST")
    updated,proof=neutral.make_crc_neutral(original,newkit,1)
    need(crc(original)==crc(updated) and original!=updated and
         original[:off]==updated[:off] and
         original[off+BANK_BYTES:]==updated[off+BANK_BYTES:],
         "complete synthetic CRC-neutral source/target failed")
    validated_bbd1(updated[off:off+BANK_BYTES])
    sectors=[i for i in range(56) if
             original[off+i*SECTOR:off+(i+1)*SECTOR]!=
             updated[off+i*SECTOR:off+(i+1)*SECTOR]]
    need(0 in sectors and 1 in sectors and any(i>=2 for i in sectors),
         "expected two metadata + audio sectors missing")
    order=sorted(i for i in sectors if i>=2)+[0,1]
    first=order[0]
    before_crc=crc(original)
    def cut_at(sector,programmed):
        temp=bytearray(original)
        at=off+sector*SECTOR
        temp[at:at+SECTOR]=b"\xff"*SECTOR
        temp[at:at+programmed]=updated[at:at+programmed]
        return {"sector":sector,"bytes_programmed":programmed,
                "original_stored_app_crc16_matches":crc(temp)==before_crc}
    partial=[cut_at(first,n) for n in (0,32,2048,4096)]
    work=bytearray(original)
    completed=[]
    for i in order:
        at=off+i*SECTOR
        work[at:at+SECTOR]=updated[at:at+SECTOR]
        completed.append({"sector":i,
            "original_stored_app_crc16_matches":crc(work)==before_crc})
    need(bytes(work)==updated and crc(work)==before_crc and
         any(not row["original_stored_app_crc16_matches"]
             for row in partial+completed),
         "interruption mismatch test or final target CRC failed")
    return {
        "simulation_only":True,"real_bootloader_behaviour_proven":False,
        "original_and_final_bank_metadata_valid":True,
        "original_and_final_app_crc_match":True,
        "sector_write_order_audio_first_metadata_last":order,
        "power_cut_during_first_sector":partial,
        "power_cut_after_each_sector":completed,
        "some_interrupted_states_fail_stored_app_crc":True,
        "rollback_journal_or_second_app_copy_exists":False,
        "conclusion":"CRC-neutral complete bank is NOT evidence of safe interrupted recovery"
    }

def audit(args):
    result={
        "report":"B178 ROM-light recovery/flash-ownership feasibility — READ ONLY",
        "layout":layout(),"native_reviews":{},
        "firmware_installation_permitted":False,
        "device_access":False,"fwsc_generated":False,
        "physical_flash_writes":False,
        "full_image_recovery_proven":False,
        "bootloader_rescue_mode_verified":False,
        "blank_bank_provisioning_supported_by_live_0x05":False,
        "owner_custom_drum_bank_and_project_preserved":False,
    }
    if args.b176_native:
        result["native_reviews"]["B176"]=native_review(args.b176_native,"B176")
    if args.b177_native:
        result["native_reviews"]["B177"]=native_review(args.b177_native,"B177")
    if len(result["native_reviews"])==2:
        delta=(result["native_reviews"]["B176"]["actual_native_app_bytes"]-
               result["native_reviews"]["B177"]["actual_native_app_bytes"])
        need(delta==188496,"native owner B176 to B177 ROM-light savings changed")
        result["linked_app_bytes_recovered"]=delta
    if args.factory_bbdk:
        import bboy_beta124_drum_bank as drums
        import beta177_fm821_rom_light_core as rom
        kit=drums.Kit.load(args.factory_bbdk)
        need(tuple(map(len,kit.samples))==rom.LENGTHS and
             all(sha(v)==rom.SAMPLE_SHA[i] for i,v in enumerate(kit.samples)),
             "owner factory archive sample SHA differs")
        result["factory_bbdk"]={"factory_16_voices_verified":True,
                               "ulaw_bytes":188498,
                               "current_custom_kit_backup":False}
    result["current_bbd1_backups"]=custom_copies(args.current_bbd1_a,
                                                  args.current_bbd1_b)
    if args.fwsc:
        result["offline_existing_FWSC"]=existing_fwsc(args.fwsc,args.identity)
    if args.simulate:
        result["synthetic_power_cut"]=simulate_power_cut()
    result["release_blockers"]=[
        "current CUSTOM full BBD1 229376-byte raw readback + provenance",
        "ABC/DX7/Bass/projects/FX/config + owner-specific backup proofs",
        "real flash-chip identity and known-good bootloader recovery from bad app CRC",
        "full app+BBD1 package replay and blank-bank provisioning outside existing B126 BEGIN",
        "source-verified physical restore consent and complete Companion scheduler",
        "independent power-loss/rollback and real hardware rehearsal authorization",
    ]
    result["decision"]="STOP: ROM-light B177 DO NOT FLASH"
    return result

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b176-native",type=Path)
    ap.add_argument("--b177-native",type=Path)
    ap.add_argument("--factory-bbdk",type=Path)
    ap.add_argument("--current-bbd1-a",type=Path)
    ap.add_argument("--current-bbd1-b",type=Path)
    ap.add_argument("--fwsc",type=Path,help="EXISTING original full FWSC; read-only")
    ap.add_argument("--identity",help="Exact FM-1_### identity with --fwsc")
    ap.add_argument("--simulate",action="store_true",
                    help="synthetic CRC-neutral 4KiB interrupted-write model")
    args=ap.parse_args(argv)
    try:
        need(bool(args.fwsc)==bool(args.identity),
             "full --fwsc and exact --identity must both be supplied")
        print(json.dumps(audit(args),sort_keys=True,indent=2))
        return 0
    except (Stop,ValueError,OSError,RuntimeError,ImportError,TypeError,
            KeyError,UnicodeError,zipfile.BadZipFile) as err:
        print("STOP:",err,file=sys.stderr)
        print("NO FWSC / DO NOT FLASH / NO DEVICE",file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
