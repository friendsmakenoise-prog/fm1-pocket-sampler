#!/usr/bin/env python3
"""B183 exact-owner B176 native C USB namespace and OTA Tx audit.

READ ONLY. Opens the original SHA-pinned B176 4-member review ZIP in memory.
Scans actual generated JieLi C for the old USB06 restore lease, tentative
USB07 collision, OTA Tx implementation and actual dispatch ordering.
This NEVER certifies that 271B SysEx transmission works or that new firmware
is bootable; those require native link and on-device independent recovery.

With --discover: search only known local B176 build root and ~/Downloads.
With --native-b176: inspect that exact ZIP. No file changes/no device.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta178_fm821_recovery_feasibility as b178
import beta183_fm821_bulk_read_native_review as b183

NAME="Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip"
PREV_SHA=b178.PINS["B176"][1]
MAX_FILE=4_000_000
MAX_HITS=15

class Stop(ValueError):
    pass

def need(ok,why):
    if not ok:raise Stop("STOP B183 native Tx audit: "+why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def approved_zip(path):
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<MAX_FILE,
         "B176 native archive missing, symlink or unexpected size: "+str(p))
    # B178 validates native file hashes, source/app/ELF exactly, app
    # architecture and BOTH pinned 4K gap/3K free static RAM hard gates.
    info=b178.native_review(p,"B176")
    raw=p.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        need(names.count(b178.PINS["B176"][0])==1,
             "exact generated native C source absent")
        native=z.read(b178.PINS["B176"][0])
    need(sha(native)==PREV_SHA,
         "B176 linked native SHA changed; do NOT infer actual USB protocol")
    return native.decode("utf-8"),info

def extract_definition(source,name):
    """Return C function body excerpt if visible, not declarations/calls."""
    pat=re.compile(r"\b"+re.escape(name)+r"\s*\([^;{}]*\)\s*\{",re.M)
    out=[]
    for m in pat.finditer(source):
        at=source.find("{",m.start(),m.end())
        depth=1
        end=at+1
        while end<len(source) and depth:
            if source[end]=="{":depth+=1
            elif source[end]=="}":depth-=1
            end+=1
        if depth==0:
            out.append(source[m.start():end])
    return out

def scan_source(source):
    """Pure scanner; conservative: 07 is NOT free unless fully audited."""
    need(type(source) is str and len(source)>=60,
         "generated native C missing/too short")
    need("b170_usb_service()" in source and
         "b126_usb_service()" in source,
         "B176 native 0x06 restore and legacy 0x05 dispatch not found")
    # 07 could be present in service helpers, not just top-level dispatch;
    # require manual review of ALL frame byte-3 references.
    handlers=[]
    rx=re.compile(r"(?:frame|req|p)\s*\[\s*3\s*\]\s*(?:!=|==)\s*"
                  r"0x([0-9a-f]{2})u?",re.I)
    for m in rx.finditer(source):
        line=source.count("\n",0,m.start())+1
        snippet=source[max(0,m.start()-105):m.end()+105].replace("\n"," ")
        handlers.append({"ns_hex":m.group(1).upper(),
                         "line":line,"context":snippet[:260]})
    # The 0x06 service is source-authenticated, but 0x07 absence in a
    # generated C source still does not mean the linked vendor libraries
    # or future changes cannot intercept this namespace.
    collisions=[h for h in handlers if h["ns_hex"]=="07"]
    definitions=extract_definition(source,"ota_wire_send")
    frame_defs=extract_definition(source,"ota_frame_get")
    frame_done=extract_definition(source,"ota_frame_done")
    # A body excerpt may expose buffer capacity and async lifetime, but
    # never claim readiness without proving all sends and USB handlers.
    def bounded(fn):
        return [
            {
                "bytes_in_function":len(body),
                "first_1600_chars":body[:1600],
                "has_271_literal":bool(re.search(r"\b271u?\b",body)),
                "mentions_queue":bool(re.search(r"queue|fifo|ring|async",body,re.I)),
                "mentions_usb_midi":bool(re.search(r"midi|usb",body,re.I)),
            } for body in fn[:4]
        ]
    return {
        "schema":"BBOY-B183-OWNER-B176-NATIVE-OTA-SOURCE-AUDIT-V1",
        "native_C_source_scanned":True,
        "legacy_0x05_and_0x06_dispatch_present":True,
        "candidate_0x07_frame_dispatch_collisions":collisions[:MAX_HITS],
        "candidate_0x07_references_total":len(collisions),
        "frame_namespace_checks":handlers[:MAX_HITS],
        "frame_namespace_checks_total":len(handlers),
        "ota_wire_send_definitions":len(definitions),
        "ota_wire_send_function_reviews":bounded(definitions),
        "ota_frame_get_definitions":len(frame_defs),
        "ota_frame_done_definitions":len(frame_done),
        "native_271_byte_TX_proven":False,
        "candidate_0x07_dispatch_collision_free_proven":False,
        "read_only":True,"device_access":False,"FWSC_created":False,
        "B177_flash_approved":False,
    }

def discover(root=ROOT,home=None):
    home=Path(home) if home is not None else Path.home()
    locations=(
        Path(root)/"hardware/ac791n/build/beta176_fm821_snapshot_cold_review",
        home/"Downloads",
    )
    found=[]
    for folder in locations:
        if not folder.is_dir() or folder.is_symlink():continue
        if folder.name=="Downloads":
            possible=[folder/NAME]
        else:
            possible=[folder/NAME]
            possible.extend(sorted(folder.glob("source-*"/Path(NAME)))
                            if False else
                            sorted(folder.glob("source-*/"+NAME)))
        for path in possible:
            if path.is_file() and not path.is_symlink():
                found.append(path)
    return sorted(set(found))

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--native-b176",type=Path)
    group.add_argument("--discover",action="store_true")
    args=parser.parse_args(argv)
    try:
        b183.check_sources()
        if args.discover:
            candidates=discover()
            need(bool(candidates),
                 "original B176 native review ZIP not in repo/build or ~/Downloads; "
                 "use --native-b176 '/exact/path/to/"+NAME+"'")
            # Multiple identical source files are fine, but reject any
            # candidate whose SHA differs from original B176.
            results=[(p,*approved_zip(p)) for p in candidates]
            path,source,info=results[0]
            need(all(src==source for _,src,_ in results),
                 "two candidate source ZIPs contain different linked C")
        else:
            path=args.native_b176
            source,info=approved_zip(path)
        result=scan_source(source)
        result["original_B176_native_review_source_sha256"]=sha(source.encode())
        result["original_B176_native_app_sha256"]=info["app_sha256"]
        result["original_B176_native_app_bytes"]=info["actual_native_app_bytes"]
        result["source_input"]=str(path)
        # A collision MUST be reviewed before using the new 07 namespace.
        need(not result["candidate_0x07_references_total"],
             "candidate 0x07 frame namespace is ALREADY dispatched in B176; "
             "choose a new namespace and re-test")
        result["status"]="PASS AUTHENTICATED B176 SOURCE AUDIT — 271B TX UNPROVEN"
        print(json.dumps(result,indent=2,sort_keys=True))
        return 0
    except (Stop,b178.Stop,b183.Stop,OSError,ValueError,TypeError,
            KeyError,zipfile.BadZipFile,UnicodeError) as e:
        print(str(e),file=sys.stderr)
        print("Original B176, B183, owner FM821 and backups untouched.",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
