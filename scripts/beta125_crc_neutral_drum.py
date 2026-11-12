#!/usr/bin/env python3
"""Beta125: OFFLINE proof of JLFS-CRC-neutral one-pad drum replacement.

A replacement in the existing FM814 BBD1 app-tail normally invalidates two
JLFS CRC16 descriptors. This experiment changes a *second* BBD1 metadata
sector's reserved 4-byte nonce and its own CRC32 so both original JLFS CRC16
values remain unchanged. No manufacturer header, A/B/C, DX7/Bass or other
NOR region is modified. An updated firmware-side reader is still REQUIRED.

This is NOT a physical writer, USB transport, safe power-cut journal, or
permission to rewrite running XIP. It creates only opt-in review artifacts.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import bboy_beta124_drum_bank as drums

APP=0x4120
APP_END=0x920dc
BASE=0x5a000
END=0x92000
SECTOR=4096
MARKER=b"BN25"
NONCE_OFFSET=32
MARKER_OFFSET=36
FM814_SHA="33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7"
BBD1_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
DEFAULT_FW=ROOT/"hardware/ac791n/build/beta124_fm814_manual_trial/FM814_Custom_Kick_MANUAL_TRIAL.fwsc"

class Stop(RuntimeError):
    pass

def need(cond,msg):
    if not cond:
        raise Stop("STOP Beta125 CRC-neutral drum proof: "+msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def crc16(raw):
    return binascii.crc_hqx(raw,0)

def meta_crc(meta):
    return zlib.crc32(meta[:28]+meta[32:])&0xffffffff

def seal_meta(meta):
    need(len(meta)==SECTOR,"metadata size changed")
    raw=bytearray(meta)
    struct.pack_into("<I",raw,28,meta_crc(raw))
    return bytes(raw)

def pad_regions():
    off=drums.HEADER_BYTES
    for voice,capacity in enumerate(drums.CAPACITY):
        yield voice,off,off+capacity
        off+=capacity
    need(off==drums.TOTAL_BYTES,"pad sizes changed")

def inspect_neutral(image):
    """Validate BBD1+BN25 redundant metadata extension without device I/O."""
    need(len(image)==drums.TOTAL_BYTES and image[:4]==drums.MAGIC,
         "wrong BBD1 image geometry")
    a=image[:SECTOR]
    b=image[SECTOR:2*SECTOR]
    need(a[MARKER_OFFSET:MARKER_OFFSET+4]==MARKER and
         b[MARKER_OFFSET:MARKER_OFFSET+4]==MARKER,
         "BN25 extension marker missing")
    for i,(x,y) in enumerate(zip(a,b)):
        need(x==y or i in range(28,36),
             "second metadata sector differs beyond nonce/CRC fields")
    need(meta_crc(a)==struct.unpack_from("<I",a,28)[0] and
         meta_crc(b)==struct.unpack_from("<I",b,28)[0],
         "independent header CRC32 mismatch")
    # Existing inspector validates the first header, all 16 pad CRC32s,
    # exact rates/addresses and untouched FF padding. Never relax audio checks.
    canonical=a+a+image[2*SECTOR:]
    details=drums.inspect_image(canonical)
    need(details["pads"] and len(details["pads"])==16,
         "16 valid pad records required")
    return details

def inspect_compatible(image):
    """Accept strictly validated legacy BBD1 or validated BN25 bank.

    This is essential for a SECOND hot-swap: only the first transaction
    starts with duplicated legacy metadata. A damaged/mixed BN25 pair
    may never be interpreted as an ordinary legacy bank.
    """
    need(len(image)==drums.TOTAL_BYTES, "incorrect original BBD1 length")
    if (image[MARKER_OFFSET:MARKER_OFFSET+4]==MARKER or
        image[SECTOR+MARKER_OFFSET:SECTOR+MARKER_OFFSET+4]==MARKER):
        return inspect_neutral(image)
    return drums.inspect_image(image)

def _solve(effects,target):
    """GF(2) elimination for a 32-bit free nonce and 16-bit JLFS CRC target."""
    pivots={}
    for bit,difference in enumerate(effects):
        mask=1<<bit
        while difference:
            pivot=difference.bit_length()-1
            if pivot not in pivots:
                pivots[pivot]=(difference,mask)
                break
            v,m=pivots[pivot]
            difference^=v
            mask^=m
    answer=0
    remaining=target
    for pivot in sorted(pivots,reverse=True):
        if remaining&(1<<pivot):
            difference,mask=pivots[pivot]
            remaining^=difference
            answer^=mask
    need(remaining==0 and len(pivots)==16,
         "nonce correction matrix does not span all 16 JLFS CRC bits")
    return answer

def make_crc_neutral(app,kit,key):
    """One-pad experiment against validated legacy BBD1 or prior BN25 bank.

    Returns candidate APP bytes + report; DOES NOT send or save a firmware.
    The current FM814 reader rejects BN25. Only a separately linked and
    validated future firmware may mount it.
    """
    need(isinstance(app,bytes) and len(app)==APP_END-APP,
         "full decrypted FM814 app.bin required")
    need(isinstance(kit,drums.Kit) and type(key) is int and 1<=key<=16,
         "valid .bbdk kit and physical key 01..16 required")
    need(drums.TOTAL_BYTES==END-BASE==229376 and
         (BASE-APP)%SECTOR==0xEE0, "pinned BBD1 geometry changed")
    start=BASE-APP
    old=app[start:start+drums.TOTAL_BYTES]
    old_info=inspect_compatible(old)
    need(len(old_info["pads"])==16,"original 16 pad image invalid")
    replacement=drums.image_from_kit(kit)
    selected=drums.KEY_TO_VOICE[key-1]
    for voice,a,b in pad_regions():
        if voice!=selected:
            need(old[a:b]==replacement[a:b] and
                 old[64+40*voice:64+40*(voice+1)]==
                 replacement[64+40*voice:64+40*(voice+1)],
                 "unselected voice or its metadata changed: "+str(voice))
    a,b=next((a,b) for voice,a,b in pad_regions() if voice==selected)
    need(old[a:b]!=replacement[a:b],
         "selected pad's PCM/ulaw data is unchanged")
    first=bytearray(replacement[:SECTOR])
    first[MARKER_OFFSET:MARKER_OFFSET+4]=MARKER
    first=seal_meta(first)
    candidate=bytearray(app)
    candidate[start:start+drums.TOTAL_BYTES]=replacement
    candidate[start:start+SECTOR]=first
    # Only second metadata's nonce varies; independently re-seal its CRC32.
    second_offset=start+SECTOR
    def with_nonce(nonce):
        second=bytearray(first)
        second[NONCE_OFFSET:NONCE_OFFSET+4]=nonce.to_bytes(4,"little")
        candidate[second_offset:second_offset+SECTOR]=seal_meta(second)
        return crc16(candidate)
    base=with_nonce(0)
    effects=[with_nonce(1<<bit)^base for bit in range(32)]
    original_crc=crc16(app)
    nonce=_solve(effects,base^original_crc)
    matched=with_nonce(nonce)
    need(matched==original_crc and
         candidate[:start]==app[:start] and
         candidate[start+drums.TOTAL_BYTES:]==app[start+drums.TOTAL_BYTES:],
         "original JLFS CRC16 or protected outer app bytes changed")
    new=bytes(candidate)
    image=new[start:start+drums.TOTAL_BYTES]
    inspect_neutral(image)
    # Independently verify the chosen pad and every other byte of the audio.
    need(image[2*SECTOR:]==replacement[2*SECTOR:],
         "audio beyond metadata drifted")
    return new,{
        "schema":"BBOY-BETA125-CRC-NEUTRAL-ONE-PAD-PROOF-V1",
        "physical_key":key,"internal_voice":selected,
        "original_app_crc16":f"{original_crc:04x}",
        "candidate_app_crc16":f"{matched:04x}",
        "crc16_unchanged":True,
        "firmware_headers_modified":False,
        "second_metadata_nonce_le":f"{nonce:08x}",
        "old_bank_sha256":sha(old),
        "new_bank_sha256":sha(image),
        "new_app_sha256":sha(new),
        "modified_4k_sectors":[hex(i*SECTOR) for i in range(BASE//SECTOR,END//SECTOR)
            if old[(i*SECTOR)-BASE:(i*SECTOR)-BASE+SECTOR]!=
               image[(i*SECTOR)-BASE:(i*SECTOR)-BASE+SECTOR]],
        "new_protocol_required":True,
        "current_fm814_reader_accepts":False,
        "live_nor_transfer_enabled":False,
        "power_loss_atomic":False,
        "xip_flash_program_safety_unverified":True,
        "note":"Offline CRC proof only; app-tail remains boot-critical and no physical NOR writer exists."
    }

def review(firmware,kit,key):
    firmware=Path(firmware).expanduser()
    need(firmware.is_file() and not firmware.is_symlink(),
         "exact FM814 FWSC file missing")
    raw=firmware.read_bytes()
    need(sha(raw)==FM814_SHA,"not the exact owner-proven FM814 trial firmware")
    logical,items=fw.parse(raw,"FM-1_814")
    plain=fw.decrypt_flash(items[0]["raw"])
    need(len(plain)==fw.FLASH and be.APP==APP and be.CFG==APP_END,
         "FM814 JLFS boundaries changed")
    rows=be.section_rows(plain)
    app=plain[APP:APP_END]
    need(fw.crc(app)==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:APP_END+be.CFG_LEN])==rows["area"]["data_crc"],
         "original FM814 app/area integrity invalid")
    need(sha(plain[BASE:END])==BBD1_SHA,
         "actual FM814 drum bank differs from physical Kick01 checkpoint")
    new,report=make_crc_neutral(app,drums.Kit.load(kit),key)
    updated=plain[:APP]+new+plain[APP_END:]
    need(fw.crc(updated[APP:APP_END])==rows["app"]["data_crc"] and
         fw.crc(updated[0x4020:APP_END+be.CFG_LEN])==rows["area"]["data_crc"],
         "outer app_area CRC16 was not preserved")
    need(updated[:BASE]==plain[:BASE] and updated[END:]==plain[END:],
         "firmware boot/CFG/VM/user regions not preserved")
    report.update({
        "parent_fm814_fwsc_sha256":FM814_SHA,
        "original_app_area_crc16":f"{rows['area']['data_crc']:04x}",
        "candidate_app_area_crc16":f"{fw.crc(updated[0x4020:APP_END+be.CFG_LEN]):04x}",
        "nor_unchanged_outside_bbd1":True,
        "device_access":False,
        "flashing_approved":False
    })
    return new[BASE-APP:END-APP],report

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--firmware",type=Path,default=DEFAULT_FW)
    ap.add_argument("--kit",type=Path,required=True)
    ap.add_argument("--key",type=int,required=True)
    ap.add_argument("--out-report",type=Path,
                    help="Optional NEW JSON report in existing folder, never overwrite")
    ap.add_argument("--out-image",type=Path,
                    help="Optional NEW .bbd1 review fixture, never a flashable FWSC")
    args=ap.parse_args(argv)
    try:
        image,report=review(args.firmware,args.kit,args.key)
        outputs=[(args.out_report, (json.dumps(report,indent=2)+"\n").encode(),".json"),
                 (args.out_image,image,".bbd1")]
        for dest,blob,extension in outputs:
            if dest is None:continue
            dest=dest.expanduser()
            need(dest.parent.is_dir() and not dest.parent.is_symlink() and
                 dest.suffix.lower()==extension and
                 not dest.exists() and not dest.is_symlink(),
                 "output must be a NEW "+extension+" file in an existing folder")
        for dest,blob,_ in outputs:
            if dest is not None:
                with dest.expanduser().open("xb") as f:f.write(blob)
        print("PASS BETA125 JLFS-CRC-NEUTRAL ONE-PAD OFFLINE PROOF")
        print(json.dumps(report,indent=2))
        print("NOT WRITABLE / NO MIDI / NO NOR / NO M-UPGRADE / NO FIRMWARE PACKAGE")
        return 0
    except (Stop,ValueError,RuntimeError,OSError,KeyError,ImportError) as exc:
        print("STOP Beta125:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
