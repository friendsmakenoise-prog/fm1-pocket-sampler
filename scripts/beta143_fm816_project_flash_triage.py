#!/usr/bin/env python3
"""B143: READ-ONLY FM816 project archive / two-copy BBJP NOR journal triage.

Always validates the user's existing desktop .bboyproj WITHOUT MODIFYING IT.
Optionally examines an EXISTING, LOCAL raw 1 MiB M-Flasher NOR dump, or
an explicitly extracted 16 KiB journal window. Does NOT access hardware,
generate firmware, perform restore, write files, or send MIDI/USB/NOR opcodes.

Only reports metadata/CRC status: no private notes/sound/project contents.
A good on-disk journal doesn't prove current hardware reads it correctly.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import struct
import sys
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"companion"))
import bboy_projectfile as projectfile
import bboy_fxproject_783 as fx

WINDOW=0x4000
BASE=0x97000
SECTOR=4096
SLOT=8192
PAYLOAD=256
CAPACITY=7616
ACTUAL_BANK=bytes.fromhex(
    "98ca2c82ba5af4e4e2d2367a64976a649ba62af2ea1b05448bba6248bba62a00"
)


# Historical C source explicitly declares 32 bytes but initializes 31.
# C zero-fills the final byte. Preserve the **actual firmware ABI** here.
assert len(ACTUAL_BANK)==32


class Stop(RuntimeError):
    pass


def need(ok,reason):
    if not ok: raise Stop("STOP B143 project journal triage: "+reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_file(path:Path,permitted:set[int]|None=None):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),"refusing missing/symlinked input")
    if permitted is not None:
        need(path.stat().st_size in permitted,"unexpected raw NOR image/window size")
    return path.read_bytes()


def inspect_project(path:Path):
    need(Path(path).expanduser().suffix==".bboyproj",
         "choose existing .bboyproj archive, not a raw MIDI dump")
    record,manifest=projectfile.open_file(Path(path).expanduser())
    meta=projectfile.sync.parse_bbp1(record)
    fx_state=fx.inspect_record(record,meta["sections"])
    need(meta["sha256"]==manifest["song_sha256"],
         "project ZIP manifest doesn't match BBP1 bytes")
    return record,{
        "project_record_sha256":meta["sha256"],
        "project_bytes":len(record),
        "generation":meta["generation"],
        "bbp1_sections":meta["sections"],
        "fx_state":fx_state["fx_state"],
        "bank_sha256":meta["bank_sha256"],
        "embedded_audio_bank":bool(manifest.get("embedded_bank")),
        "format_and_crc_verified":True,
        "file_modified":False,
    }


def classify_slot(section:bytes,index:int,bank:bytes):
    """Mimic StageBE journal inspect() on immutable bytes, no decompression."""
    need(len(section)==SLOT and index in (0,1),"invalid 8192-byte journal slot")
    base=index*SLOT
    header=section[:64]
    row={
        "slot":index,
        "physical_start":f"0x{BASE+base:05x}",
        "state":"UNKNOWN",
        "committed":False,
        "valid_journal_envelope":False,
        "record_kind":None,
        "record_matches_desktop_bbp1":False,
    }
    if header==b"\xff"*64:
        row["state"]="EMPTY" if section==b"\xff"*SLOT else "FOREIGN_OR_PARTIAL"
        return row
    if header[:4]!=b"BBJP":
        row["state"]="FOREIGN_FORMAT"
        return row
    if (header[4]!=1 or header[5]!=index or header[6:8]!=b"\0\0"
            or struct.unpack_from("<I",header,60)[0]!=zlib.crc32(header[:60])):
        row["state"]="INTERRUPTED_HEADER"
        return row
    if header[20:52]!=ACTUAL_BANK:
        row["state"]="JOURNAL_BANK_MISMATCH"
        return row
    size=struct.unpack_from("<H",header,8)[0]
    gen=struct.unpack_from("<I",header,12)[0]
    crc=struct.unpack_from("<I",header,16)[0]
    row.update(generation=gen,payload_bytes=size)
    if not 56<=size<=CAPACITY:
        row["state"]="INVALID_SIZE"
        return row
    if section[128:132]!=b"DONE":
        row["state"]="NOT_COMMITTED"
        return row
    body=section[PAYLOAD:PAYLOAD+size]
    if zlib.crc32(body)!=crc:
        row["state"]="PAYLOAD_CRC_MISMATCH"
        return row
    row["record_kind"]=body[:4].decode("ascii",errors="replace")
    if body[:4] not in (b"BBP1",b"BBP2"):
        row["state"]="UNKNOWN_RECORD_FORMAT"
        return row
    if body[20:52]!=bank:
        row["state"]="PROJECT_BANK_MISMATCH"
        return row
    if struct.unpack_from("<I",body,12)[0]!=gen:
        row["state"]="PROJECT_GENERATION_MISMATCH"
        return row
    row["state"]="JOURNAL_ENVELOPE_VALID"
    row["committed"]=True
    row["valid_journal_envelope"]=True
    row["payload_sha256"]=sha(body)
    return row


def inspect_nor(data:bytes,record:bytes):
    need(len(data) in (WINDOW,0x100000),"raw physical NOR must be 16KiB or exact 1MiB")
    window=data if len(data)==WINDOW else data[BASE:BASE+WINDOW]
    bank=record[20:52]
    results=[classify_slot(window[i*SLOT:(i+1)*SLOT],i,bank) for i in (0,1)]
    for row in results:
        if row["valid_journal_envelope"] and row["record_kind"]=="BBP1":
            off=row["slot"]*SLOT
            n=row["payload_bytes"]
            row["record_matches_desktop_bbp1"]=(window[off+PAYLOAD:off+PAYLOAD+n]==record)
    valid=[row for row in results if row["valid_journal_envelope"]]
    suggested=None
    if valid:
        best=valid[0]
        for row in valid[1:]:
            d=(row["generation"]-best["generation"])&0xffffffff
            if 0<d<0x80000000:best=row
        suggested=best["slot"]
    return {
        "journal_window":"0x97000..0x9afff",
        "owned_slot_count":2,
        "slots":results,
        "newest_authenticated_slot":suggested,
        "at_least_one_committed_envelope":bool(valid),
        "bbp2_rehydration_verified":False,
        "live_spi_read_success_verified":False,
        "hardware_flash_modified":False,
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project",required=True,type=Path)
    parser.add_argument("--existing-raw-nor",type=Path,default=None)
    args=parser.parse_args(argv)
    try:
        song,meta=inspect_project(args.project)
        print("PASS: Mac project archive BBP1 signature, CRC32, manifest and FX")
        for key,value in meta.items():
            print(" ",key,":",value)
        if args.existing_raw_nor is not None:
            raw=read_file(args.existing_raw_nor,{WINDOW,0x100000})
            state=inspect_nor(raw,song)
            print("FLASH: existing OFFLINE NOR image only; NO physical read")
            for slot in state["slots"]:
                print("  Slot",slot["slot"],slot["physical_start"],slot["state"],
                      "generation:",slot.get("generation","?"),
                      "kind:",slot["record_kind"],
                      "matches Mac BBP1:",slot["record_matches_desktop_bbp1"])
            print("Newest authenticated slot:",state["newest_authenticated_slot"])
            if not state["at_least_one_committed_envelope"]:
                print("No fully authenticated BBJP envelope in supplied old snapshot; "
                      "do NOT assume current live flash matches this image.")
            else:
                print("Journal envelope passes CRC/bank on disk; "
                      "BBP2 inflate, live device reads and full musical validation NOT proven.")
        else:
            print("ONBOARD FLASH FAILURE CAUSE UNKNOWN: no physical journal data was examined")
        print("PROJECT AND ALL INPUTS UNCHANGED / NO MIDI / NO USB / NO NOR WRITES")
        return 0
    except (Stop,FileNotFoundError,ValueError,OSError,KeyError,RuntimeError) as e:
        print("STOP:",e,file=sys.stderr);return 1


if __name__=="__main__":
    raise SystemExit(main())
