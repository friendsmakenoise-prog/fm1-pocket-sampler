#!/usr/bin/env python3
"""B177: export authentic factory drum ROM from owner's native B176 ZIP.

OFFLINE .bbdk only, using existing Companion Kit.save/Kit.load. The script
has NO USB/MIDI/NOR or FWSC packaging code, never overwrites a file, and
cannot be used to install anything on the FM-1.
"""
from __future__ import annotations
import argparse
import hashlib
import io
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta177_fm821_rom_light_core as rom
import bboy_beta124_drum_bank as drum

EXACT_SOURCE_NAME="B176_FM821_SNAPSHOT_COLD_REVIEW_ONLY_DO_NOT_FLASH.c"
MAX_NATIVE_BUNDLE=4_000_000

def need(ok,msg):
    if not ok:raise rom.Stop("STOP B177 owner factory kit: "+msg)

def factory_kit_from_source(src:bytes):
    need(hashlib.sha256(src).hexdigest()==rom.PARENT_B176_SHA,
         "source not exact owner linked B176")
    text=src.decode("utf-8")
    proof=rom.scan(text)
    need(proof.bytes_rom==188498 and proof.pad_count==16,
         "original 16 voice/geometry proof failed")
    need(tuple(drum.SOURCE_SYMBOLS)==rom.SYMBOLS and
         tuple(drum.ORIGINAL_LENGTHS)==rom.LENGTHS and
         tuple(drum.RATES)==rom.RATES and
         tuple(drum.KEY_TO_VOICE)==rom.KEY_TO_VOICE,
         "Companion factory kit identity/rates/keys drift")
    matches=list(rom.ARRAY.finditer(text))
    audio=tuple(bytes(rom.nums(m.group("body"))) for m in matches)
    kit=drum.Kit(audio,drum.SAMPLE_NAMES,rom.PARENT_B176_SHA)
    need(tuple(len(v) for v in audio)==rom.LENGTHS and
         all(hashlib.sha256(raw).hexdigest()==rom.SAMPLE_SHA[i]
             for i,raw in enumerate(audio)),
         "ROM source does not match every pinned voice SHA")
    return kit

def export(native_zip:Path,destination:Path):
    need(native_zip.is_file() and not native_zip.is_symlink() and
         100_000<native_zip.stat().st_size<=MAX_NATIVE_BUNDLE,
         "B176 source ZIP missing/unsafe/oversize")
    need(destination.suffix.lower()==".bbdk" and
         destination.parent.is_dir() and not destination.exists() and
         not destination.is_symlink(),
         "choose a new .bbdk filename in an existing directory")
    with zipfile.ZipFile(native_zip) as z:
        members=z.namelist()
        need(members.count(EXACT_SOURCE_NAME)==1 and
             len(members)==4 and len(set(members))==4,
             "not exact 4-member B176 native review ZIP")
        need(z.getinfo(EXACT_SOURCE_NAME).file_size<=1_500_000,
             "oversize source in ZIP")
        src=z.read(EXACT_SOURCE_NAME)
    kit=factory_kit_from_source(src)
    kit.save(destination)
    loaded=drum.Kit.load(destination)
    need(loaded.samples==kit.samples and
         loaded.names==kit.names and
         loaded.manifest()==kit.manifest(),
         "archived factory kit byte readback did not match")
    return {
        "factory_archive":str(destination),
        "source_sha256":rom.PARENT_B176_SHA,
        "archive_sha256":hashlib.sha256(destination.read_bytes()).hexdigest(),
        "original_drums":len(kit.samples),
        "original_ulaw_bytes":sum(map(len,kit.samples)),
        "format":"BBOY-BETA124-DRUM-KIT-V1",
        "device_written":False,"firmware_image_created":False,
        "automatic_restoration_available":False,
    }

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native-zip",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args(argv)
    try:
        summary=export(args.native_zip,args.out)
        for key,val in summary.items():print(key+":",val)
        print("OFFLINE ONLY / NO FWSC / DO NOT FLASH / NO USB / NO MIDI / NO NOR")
        return 0
    except (rom.Stop,drum.DrumError,ValueError,OSError,zipfile.BadZipFile,
            UnicodeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
