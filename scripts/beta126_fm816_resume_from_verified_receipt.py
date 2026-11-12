#!/usr/bin/env python3
"""FM816: verify a successful drum-swap receipt and restore its editable kit.

OFFLINE by default. Creates a NEW .bbdk from the *verified last bank*,
not the original pre-swap FM816 image. The existing full Companion's
16-drum editor can open that .bbdk before preparing the NEXT pad.
An optional device probe performs only USB identity, 0x05 CAPS and
32-byte READs of the physically changed sectors, twice each. It
cannot BEGIN, erase, program, seal or verify a NOR write.

A positive result confirms the specific receipt and readback, not
atomic power-cut recovery or unrelated user banks.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import secrets
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta126_drum_plan as planner
import bboy_beta126_drum_wire as wire
import bboy_beta124_drum_bank as drums
import beta125_crc_neutral_drum as neutral
import beta126_drum_swap as transfer
import stageaz_fwsc as fw
import stagebe_package as be
import beta126_fm816_prepare_manual_trial as staged

DEFAULT_FW=staged.DEST/staged.TRIAL_FWSC
BACKUPS=transfer.BACKUPS
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP FM816 verified drum receipt: "+msg)

def _safe_json(path):
    return json.loads(planner._file(path,planner.MAX_RECEIPT_BYTES))

def inspect_receipt(folder,firmware=DEFAULT_FW):
    """Strict offline proof: source, updated BN25 bank, entire sector ledger."""
    folder=Path(folder).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "choose a real physically verified PadNN_... receipt folder")
    parent=planner.firmware_plain(firmware)
    manifest=_safe_json(folder/"manifest.json")
    actual=_safe_json(folder/"physical_transfer_receipt.json")
    before=planner._file(folder/"old_drums.bbd1",drums.TOTAL_BYTES)
    after=planner._verified_prior_bank(folder)
    key=manifest.get("physical_key")
    need(type(key) is int and 1<=key<=16 and
         actual.get("physical_key")==key and
         manifest.get("old_bbd1_sha256")==wire.sha(before) and
         manifest.get("target_bbd1_sha256")==actual.get("new_bbd1_sha256")==
         wire.sha(after) and
         (manifest.get("two_physical_reads_per_changed_sector") is True or
          (manifest.get("two_physical_reads_per_changed_sector") is False and
           manifest.get("pre_erase_physical_reads_per_sector")==1 and
           manifest.get("source_sector_verified_against_expected_crc32") is True and
           actual.get("post_verify_independent_raw_sector_readback") is True)) and
         manifest.get("before_nor_erase") is True and
         actual.get("all_changed_raw_sectors_readback_verified") is True,
         "transfer receipt/old and new bank hashes or physical confirmation inconsistent")
    old_info=neutral.inspect_compatible(before)
    new_info=neutral.inspect_neutral(after)
    chosen=drums.KEY_TO_VOICE[key-1]
    for voice in range(16):
        if voice!=chosen:
            need(old_info["pads"][voice]==new_info["pads"][voice],
                 "unselected drum metadata or audio changed: voice "+str(voice))
    old_app=parent[:wire.BASE]+before+parent[wire.END:]
    new_app=parent[:wire.BASE]+after+parent[wire.END:]
    rows=be.section_rows(parent)
    for whole in (old_app,new_app):
        need(fw.crc(whole[be.APP:be.CFG])==rows["app"]["data_crc"] and
             fw.crc(whole[0x4020:be.CFG+be.CFG_LEN])==
             rows["area"]["data_crc"],
             "old or new receipt drum bank changes firmware JLFS CRC16")
    old_raw=fw.encrypt_flash(old_app)
    new_raw=fw.encrypt_flash(new_app)
    changed=[]
    for sector in range(wire.SIZE//wire.SECTOR):
        a=wire.BASE+sector*wire.SECTOR
        before_sector=old_raw[a:a+wire.SECTOR]
        after_sector=new_raw[a:a+wire.SECTOR]
        if before_sector!=after_sector:changed.append(sector)
    ordered=sorted((n for n in changed if n>=2))+[n for n in (0,1) if n in changed]
    entries=manifest.get("sectors")
    need(isinstance(entries,list) and len(entries)==len(ordered) and
         3<=len(ordered)<=drums.CAPACITY[chosen]//drums.SECTOR+2 and
         [row.get("sector") for row in entries if isinstance(row,dict)]==ordered and
         actual.get("changed_sector_indices")==ordered and
         ordered[-2:]==[0,1] and
         all(wire.allowed(key,n) for n in ordered),
         "receipt sector list differs from actual single-pad encrypted changes")
    sectors=[]
    for entry,idx in zip(entries,ordered):
        address=wire.BASE+idx*wire.SECTOR
        saved=entry.get("saved_file")
        need(type(saved) is str and saved==
             f"old_sector_{idx:02d}_{address:06x}.bin" and
             entry.get("physical_address")==hex(address),
             "unsafe receipt filename/address or changed sector order")
        old_sector=old_raw[address:address+wire.SECTOR]
        new_sector=new_raw[address:address+wire.SECTOR]
        need(planner._file(folder/saved,wire.SECTOR)==old_sector and
             entry.get("old_sha256")==wire.sha(old_sector) and
             entry.get("target_sha256")==wire.sha(new_sector),
             "raw pre-erase backup or new physical sector checksum changed")
        sectors.append(wire.SectorChange(idx,old_sector,new_sector))
    return {
        "folder":folder,"key":key,
        "old_bank_sha256":wire.sha(before),"new_bank_sha256":wire.sha(after),
        "new_bank":after,
        "sectors":tuple(sectors),
        "firmware_sha256":planner.FWSC_SHA256,
        "changed_sector_addresses":[hex(s.address) for s in sectors],
        "physical_receipt_claims_double_readback":True,
        "device_access":False
    }

def kit_from_verified_bank(record):
    """Extract the *latest* 16 encoded voices, labels and fixed rates."""
    bank=record["new_bank"]
    details=neutral.inspect_neutral(bank)
    off=drums.HEADER_BYTES
    samples=[]
    labels=[]
    for i,cap in enumerate(drums.CAPACITY):
        length=details["pads"][i]["length"]
        name=details["pads"][i]["name"]
        need(type(length) is int and 0<length<=cap,
             "stored voice length invalid")
        raw=bank[off:off+length]
        need(drums.sha(raw)==details["pads"][i]["sha256"],
             "one recovered voice differs from BN25 bank")
        samples.append(raw)
        labels.append(name)
        off+=cap
    need(off==drums.TOTAL_BYTES,"source 16-voice offsets drifted")
    return drums.Kit(samples,labels)

def export_kit(record,path):
    """New file only. Never overwrites original .bbdk or receipts."""
    kit=kit_from_verified_bank(record)
    path=Path(path).expanduser()
    need(path.suffix.lower()==".bbdk" and path.parent.is_dir() and
         not path.parent.is_symlink() and not path.exists() and
         not path.is_symlink(),
         "select a NEW .bbdk path in an existing directory")
    kit.save(path)
    reread=drums.Kit.load(path)
    need(reread.samples==kit.samples and reread.names==kit.names,
         "saved edited-bank recovery kit differs on readback")
    return path

def compare_physical(sector,one,two):
    need(len(one)==len(two)==wire.SECTOR and one==two==sector.new,
         "physical NOR differs from verified receipt at "+hex(sector.address))
    return wire.sha(one)

def probe(record,port):
    """READ ONLY: exact FM816 identity, CAPS, then double READ changed sectors."""
    need(type(port) is str and bool(port),"explicit common FM-1 MIDI port required")
    usb=transfer._usb()
    ports=usb.list_ports()
    need(port in ports.inputs and port in ports.outputs,
         "MIDI port not present in both input and output listings")
    identity=usb.probe_identity(port,port,timeout=3.0)
    need(identity==transfer.IDENTITY=="FM-1_816",
         "not the approved live FM816 identity")
    mido=usb._mido()
    nonce=secrets.randbelow(16383)+1
    results=[]
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        status,_=transfer._exchange(rx,tx,mido,wire.CAPS,nonce,
                                    timeout=4.0,retry=True)
        need(status==wire.OK,"device did not acknowledge read-only capabilities")
        for s in record["sectors"]:
            print("READ ONLY changed sector",hex(s.address),"twice",flush=True)
            one=transfer._read_sector(rx,tx,mido,s.index,nonce)
            two=transfer._read_sector(rx,tx,mido,s.index,nonce)
            digest=compare_physical(s,one,two)
            results.append({"address":hex(s.address),"sha256":digest})
    print("PASS FM816 POST-SWAP PHYSICAL RECEIPT READBACK")
    print("NO BEGIN / NO NOR ERASE / NO DATA WRITE / NO M-UPGRADE")
    return results

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt",type=Path,required=True,
                        help="Existing PadNN... receipt folder from last physical PASS")
    parser.add_argument("--firmware",type=Path,default=DEFAULT_FW)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check",action="store_true",
                        help="Offline audit of receipt, metadata, 16 sounds and raw sectors")
    action.add_argument("--export-kit",type=Path,
                        help="Create a NEW current-kit .bbdk for the 16-drum editor")
    action.add_argument("--probe",action="store_true",
                        help="READ ONLY: confirm changed raw sectors twice on FM816")
    parser.add_argument("--port",default=None)
    args=parser.parse_args(argv)
    try:
        record=inspect_receipt(args.receipt,args.firmware)
        print("PASS FM816 RECEIPT / BN25 / EXACT ENCRYPTED SECTOR LEDGER")
        print("Physical key:",record["key"])
        print("New current bank SHA256:",record["new_bank_sha256"])
        print("Changed physical NOR:",", ".join(record["changed_sector_addresses"]))
        if args.export_kit:
            path=export_kit(record,args.export_kit)
            print("PASS NEW CURRENT-STATE 16-DRUM EDITABLE .bbdk:",path)
            print("Load this .bbdk into the ORIGINAL 16-drum editor before any next pad edit.")
        elif args.probe:
            need(args.port is not None,"--probe requires --port")
            probe(record,args.port)
        else:
            print("OFFLINE ONLY / NO MIDI / NO NOR / NO FIRMWARE FLASH")
        return 0
    except (Stop,planner.Stop,neutral.Stop,drums.DrumError,
            wire.DrumWireError,transfer.Stop,ValueError,RuntimeError,
            ImportError,OSError,KeyError,TypeError) as e:
        print("STOP FM816 receipt audit:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
