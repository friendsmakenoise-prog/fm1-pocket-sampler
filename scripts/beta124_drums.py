#!/usr/bin/env python3
"""FM812 Beta 1.2.4 drum-kit CLI — source extraction / editing / audit OFFLINE.

Never talks to FM-1, never prepares an OTA/FWSC or grants NOR write permission.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"companion"))
import bboy_beta124_drum_bank as bank

ROM=ROOT/"hardware/ac791n/reference/FM793_verified_source.c"
FM812=ROOT/"hardware/ac791n/build/beta123_dx7_bass_nor/BBOY_Beta_1_2_3_FM812_DX7_BASS_NOR_ONLY_SOURCE_ONLY.c"

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="op",required=True)
    extract=sub.add_parser("extract",help="Extract authenticated 16 voice ROM kit to new .bbdk archive")
    extract.add_argument("--reference",type=Path,default=ROM)
    extract.add_argument("--out",type=Path,required=True)
    parent=sub.add_parser("verify-fm812-rom",help="Compare the full 16 ROM sounds against actual generated FM812 source")
    parent.add_argument("--reference",type=Path,default=ROM)
    parent.add_argument("--fm812-source",type=Path,default=FM812)
    inspect=sub.add_parser("inspect",help="Validate all 16 drums and mapping in an existing .bbdk")
    inspect.add_argument("--kit",type=Path,required=True)
    replace=sub.add_parser("replace",help="Prepare one new WAV in an existing offline kit")
    replace.add_argument("--kit",type=Path,required=True)
    replace.add_argument("--key",type=int,required=True,help="physical drum key 1 through 16")
    replace.add_argument("--wav",type=Path,required=True)
    replace.add_argument("--start",type=float,default=0.0)
    replace.add_argument("--duration",type=float,help="selected WAV seconds; omit to use rest")
    replace.add_argument("--fade-ms",type=int,default=5,choices=[0,2,5,10,20])
    replace.add_argument("--out",type=Path,required=True)
    image=sub.add_parser("make-image",help="Host-only BBD1 fixed-sector format fixture (NOT FLASHABLE)")
    image.add_argument("--kit",type=Path,required=True)
    image.add_argument("--out",type=Path,required=True)
    verify=sub.add_parser("verify-image",help="Strictly validate local BBD1 229376-byte host fixture")
    verify.add_argument("--image",type=Path,required=True)

    a=p.parse_args(argv)
    try:
        if a.op=="extract":
            kit=bank.canonical_samples(a.reference)
            kit.save(a.out)
            print("PASS: extracted all 16 canonical u-law drum sounds")
            print("ROM source SHA-256:",kit.source_sha)
            print("Original drum audio bytes:",sum(map(len,kit.samples)))
            print("Archived kit:",a.out)
        elif a.op=="verify-fm812-rom":
            expected=bank.canonical_samples(a.reference)
            actual=bank.canonical_samples(a.fm812_source)
            bank.need(actual.samples==expected.samples,
                      "FM812 embedded drum voice data changed versus the pinned ROM source")
            bank.need(actual.names==expected.names and
                      bank.ORIGINAL_LENGTHS==tuple(map(len,actual.samples)),
                      "FM812 drum names/lengths changed")
            print("PASS: actual generated FM812 source retains all 16 authentic ROM drums byte-exact")
            print("FM812 generated source SHA-256:",actual.source_sha)
            print("Reference source SHA-256:",expected.source_sha)
        elif a.op=="inspect":
            kit=bank.Kit.load(a.kit)
            print(json.dumps(kit.manifest(),indent=2))
            print("PASS: all 16 drum sounds validated offline")
        elif a.op=="replace":
            old=bank.Kit.load(a.kit)
            new=old.replace_wav(a.key,a.wav,start=a.start,
                                duration=a.duration,fade_ms=a.fade_ms)
            selected=bank.KEY_TO_VOICE[a.key-1]
            bank.need(sum(new.samples[i]!=old.samples[i] for i in range(16))==1,
                      "replacement did not change exactly one voice")
            new.save(a.out)
            print("PASS: physical key",a.key,"-> internal voice",selected,
                  "|",new.names[selected],"|",len(new.samples[selected]),
                  "bytes at",bank.RATES[selected],"Hz")
            print("PASS: remaining 15 encoded drum sounds preserved byte-for-byte")
            print("Prepared offline kit:",a.out)
        elif a.op=="make-image":
            kit=bank.Kit.load(a.kit)
            target=a.out.expanduser()
            bank.need(target.suffix.lower()==".bbd1" and target.parent.is_dir() and
                      not target.exists() and not target.is_symlink(),
                      "choose NEW .bbd1 filename in existing directory (NOT .fwsc)")
            raw=bank.image_from_kit(kit)
            with target.open("xb") as fd:fd.write(raw)
            bank.need(target.read_bytes()==raw,"host image write changed bytes")
            print(json.dumps(bank.inspect_image(raw),indent=2))
            print("HOST INSPECTION IMAGE ONLY; NO FLASH ADDRESS OR TRANSFER SERVICE")
        else:
            target=a.image.expanduser()
            bank.need(target.is_file() and not target.is_symlink() and
                      target.stat().st_size==bank.TOTAL_BYTES,
                      "missing or incorrectly sized BBD1 fixture")
            report=bank.inspect_image(target.read_bytes())
            print(json.dumps(report,indent=2))
            print("PASS: OFFLINE BBD1 geometry/CRC/padding")
        print("NO USB / NO NOR WRITES / NO FIRMWARE CHANGES")
        return 0
    except (OSError,ValueError,RuntimeError,ImportError,KeyError,EOFError) as e:
        print("STOP FM812 BETA124 DRUMS:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
