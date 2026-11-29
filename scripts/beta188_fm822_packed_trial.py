#!/usr/bin/env python3
"""Explicit owner-run read-only acceptance for exact B188 FM822 trial.
No updater, writers, song uploads, legacy write authorization or recovery
commands. Existing FM821 production Companion remains untouched.
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import sys
import time
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_usb as usb
import bboy_beta186_packed_bank_review as packed
import bboy_beta187_checksum_review as checksums
import bboy_beta183_packed128_wire as drum
import beta188_fm822_packed_review_package as package
IDENTITY="FM-1_822"
PROJECT_SHA="87e22b2d479ca0f820fd8eda5aed6644727812ed04973e6c5963a09e034a5d3e"
CANDIDATE_SHA="a0140dbe282af57af341e6bd0edced116a51172554b12e1328f77967ee575541"
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B188 FM822 trial: "+msg)
def reference(path):
    raw,doc,bank,encrypted=package.project_data(path)
    need(package.p.sha(raw)==PROJECT_SHA,"select exact complete project used for B188 packaging")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {"samples":{s:z.read("sounds/"+s+".ulaw") for s in "ABC"},
                "dx7_bass":z.read("sounds/dx7_bass_bank.bin"),
                "drum_raw":encrypted,"drums":bank}
class ReadOnlyTx:
    """Wire allowlist enforced at the final send boundary, not just callers."""
    def __init__(self,tx):
        self.tx=tx;self.count=0
    def send(self,msg):
        need(getattr(msg,"type",None)=="sysex","only read-only SysEx permitted")
        raw=bytes(msg.data)
        need(len(raw)==12 and raw[:4]==b"\x7d\x42\x42\x07","unexpected namespace/length")
        op=raw[4];nonce=raw[5]|raw[6]<<7;item=raw[7];index=raw[8]|raw[9]<<7
        if op in (packed.CAPS,packed.OPEN,packed.READ,packed.END):
            expected=packed.packet(op,nonce,item,index)
        elif op in (drum.CAPS,drum.READ):
            expected=drum.packet(op,nonce,item,index)
        elif op in (checksums.BANK_CRC,checksums.DRUM_CRC):
            expected=checksums.packet(op,nonce,item)
        else:raise RuntimeError("STOP: non-read-only opcode")
        need(raw==expected,"noncanonical read request")
        self.tx.send(msg);self.count+=1
def compare_exact(data,ref):
    return {"sample_"+s:data["samples"][s]==ref["samples"][s] for s in "ABC"} | {
        "dx7_bass":data["dx7_bass"]==ref["dx7_bass"],
        "drum_raw":data["drum_raw"]==ref["drum_raw"],
        "drums":data["drums"]==ref["drums"]}
def trial(port_in,port_out,ref,progress=None):
    ports=usb.list_ports()
    need(port_in in ports.inputs and port_out in ports.outputs,"selected endpoints unavailable")
    need(usb.probe_identity(port_in,port_out,timeout=4.)==IDENTITY,
         "not FM822; packed commands never sent to older firmware")
    mido=usb._mido()
    with mido.open_input(port_in) as rx,mido.open_output(port_out) as raw_tx:
        tx=ReadOnlyTx(raw_tx)
        start=time.monotonic()
        inventory=checksums.inventory(rx,tx,mido)
        inventory_s=time.monotonic()-start
        need(tx.count==60,"unexpected inventory request count")
        advisory=checksums.compare(inventory,ref)
        if progress:progress("Checksum inventory complete; packed double read",0,61)
        start=time.monotonic()
        data=packed.capture_review(rx,tx,mido,progress)
        capture_s=time.monotonic()-start
        need(tx.count==7390,"unexpected complete read request count")
    need(usb.probe_identity(port_in,port_out,timeout=4.)==IDENTITY,"identity changed during trial")
    # The injected historical validator uses an FM821 schema internally.
    # Never publish its identity as a physical FM821 backup or patch its globals.
    # This trial reports only the actual FM822 identity, verified contents and timings.
    exact=compare_exact(data,ref)
    verified=all(exact.values())
    crc_exact=checksums.compare(inventory,data)
    stable=not crc_exact["candidate_changed_banks"] and not crc_exact["candidate_changed_drum_sectors"]
    return {"status":"PASS" if verified and stable else "STOP: BANK OR CHECKSUM MISMATCH",
            "physical_identity":IDENTITY,"reference_project_sha256":PROJECT_SHA,
            "candidate_expected_sha256":CANDIDATE_SHA,"installed_binary_hash_measured":False,
            "checksum_seconds":round(inventory_s,3),"packed_double_read_seconds":round(capture_s,3),
            "checksum_requests":60,"packed_requests":7330,"packed_data_replies":7312,
            "all_sound_components_exact":verified,"component_matches":exact,
            "checksum_matches_physical_capture":stable,"advisory_vs_reference":advisory,
            "physical_double_read_verified":True,"song_tested":False,
            "device_modified":False,"write_authorized":False}
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project",type=Path,required=True)
    ap.add_argument("--read-only-trial",action="store_true",required=True)
    ap.add_argument("--input");ap.add_argument("--output")
    args=ap.parse_args(argv)
    try:
        ref=reference(args.project)
        if args.input or args.output:
            need(bool(args.input and args.output),"supply both exact ports")
            pair=(args.input,args.output)
        else:
            pair=usb.likely_pair(usb.list_ports())
            need(pair is not None,"no unique FM-1 MIDI pair; supply --input and --output")
        print("READ ONLY FM822:",pair,file=sys.stderr)
        report=trial(*pair,ref,lambda stage,done,total:print(f"{stage}: {done}/{total}",file=sys.stderr))
        print(json.dumps(report,indent=2,sort_keys=True))
        return 0 if report["status"]=="PASS" else 1
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
