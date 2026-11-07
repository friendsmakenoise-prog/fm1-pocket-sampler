#!/usr/bin/env python3
"""FM814 distinct-identity package derived ONLY from audited FM813.

The FM-1 M-UPGRADE updater can reject a firmware with the SAME
8-character product/version identity as its installed firmware.
The reviewed static BBD1 kick experiment was packaged as FM-1_813;
this OFFLINE step creates FM-1_814 without recompiling a single
instruction, changing the bank, touching manufacturer regions,
connecting a MIDI device, or flashing the FM-1.

STRICTLY REVIEW ONLY until the independently derived FM814 UFW/JLFS
audit, installed FULL FM814 Companion, 4-bank backup/rollback checks,
and owner-controlled manufacturer M-UPGRADE trial are completed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta124_fm813_independent_preflight as fm813
import stageaz_fwsc as fw
import stagebe_package as be

OLD_ID="FM-1_813"
NEW_ID="FM-1_814"
OLD_SHA="061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162"
FM812_SHA="e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa"
BBD1_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
APP_START=0x4120
APP_END=0x920dc
BANK_START=0x5a000
BANK_END=0x92000
LINKED_BYTES=340128
BEFORE=b"FM-1_813"
AFTER=b"FM-1_814"
OUT=ROOT/"hardware/ac791n/build/beta124_fm814_distinct_identity"
FILENAME="BBOY_Beta_1_2_4_FM-1_814_DRUM_APP_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT="Beta124_FM814_Distinct_Identity_Review_Report.json"

class Stop(RuntimeError):
    pass

def need(condition,description):
    if not condition:
        raise Stop("STOP FM814 distinct identity: "+description)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def alter_plaintext(plain):
    """Rework exactly two firmware program identity strings and two CRC rows.

    Critically the original custom BBD1 56-sector bank is bit-for-bit
    identical, and a future firmware rebuild is NOT substituted.
    """
    need(len(plain)==fw.FLASH and
         (be.APP,be.CFG,be.APP_LEN)==(APP_START,APP_END,APP_END-APP_START),
         "original JieLi/JLFS application geometry changed")
    original=be.section_rows(plain)
    need(original["app"]["length"]==be.APP_LEN and
         original["app"]["offset"]==APP_START-0x4000,
         "original JLFS app descriptor changed")
    need(fw.crc(plain[APP_START:APP_END])==original["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==original["area"]["data_crc"],
         "original FM813 JLFS CRCs invalid")
    old=plain[APP_START:APP_START+LINKED_BYTES]
    need(old.count(BEFORE)==2 and old.count(AFTER)==0,
         "FM813 native program not exactly two expected old identities")
    image=plain[BANK_START:BANK_END]
    need(sha(image)==BBD1_SHA,
         "reviewed custom Kick BBD1 audio image differs")
    edited=bytearray(plain)
    edited[APP_START:APP_START+LINKED_BYTES]=old.replace(BEFORE,AFTER)
    fw.set_jlfs_crc(edited,0x4020,edited[APP_START:APP_END])
    fw.set_jlfs_crc(edited,0x4000,edited[0x4020:be.CFG+be.CFG_LEN])
    new=bytes(edited)
    updated=be.section_rows(new)
    need(fw.crc(new[APP_START:APP_END])==updated["app"]["data_crc"] and
         fw.crc(new[0x4020:be.CFG+be.CFG_LEN])==updated["area"]["data_crc"],
         "new FM814 JLFS CRCs invalid")
    need(new[BANK_START:BANK_END]==image and
         new[APP_START+LINKED_BYTES:APP_END]==
         plain[APP_START+LINKED_BYTES:APP_END],
         "custom BBD1 bank / gap / FF pad modified during version update")
    need(new[:0x4000]==plain[:0x4000] and
         new[APP_END:]==plain[APP_END:],
         "manufacturer bootloader / CFG / VM / projects modified")
    need(updated.keys()==original.keys() and
         all(updated[n][k]==original[n][k]
             for n in original
             for k in ("name","offset","length","attr")),
         "JLFS file descriptors changed")
    allowed_header={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    differences={i for i,(a,b) in enumerate(zip(plain,new)) if a!=b}
    allowed_text={APP_START+j for j,(a,b) in enumerate(zip(old,old.replace(BEFORE,AFTER))) if a!=b}
    need(differences<=allowed_header|allowed_text and
         len(allowed_text)==2 and
         all(i in differences for i in allowed_text),
         "version update changed app code beyond two final 8-byte identity strings")
    return new,{"modified_identity_byte_offsets":[hex(i) for i in sorted(allowed_text)],
                "custom_bbd1_sha256":sha(image),"linked_bytes":LINKED_BYTES,
                "manufacturer_regions_preserved":True,"jlfs_app_areas_rechecksummed":True}

def package_from_fm813(blob):
    need(sha(blob)==OLD_SHA,
         "owner-approved independently audited FM813 parent SHA does not match")
    logical,original_items=fw.parse(blob,OLD_ID)
    plain=fw.decrypt_flash(original_items[0]["raw"])
    edited,info=alter_plaintext(plain)
    newblob=fw.rewrap(blob,logical,fw.encrypt_flash(edited),NEW_ID)
    newlogical,new_items=fw.parse(newblob,NEW_ID)
    need(len(newblob)==len(blob) and
         len(new_items)==len(original_items)==8 and
         [p["raw"] for p in new_items[1:]]==[p["raw"] for p in original_items[1:]],
         "protected UFW members, envelope or payload sizes changed")
    need(fw.decrypt_flash(new_items[0]["raw"])==edited,
         "encrypted FM814 roundtrip did not recover exact reviewed plaintext")
    need(newlogical[:64]!=logical[:64] or newblob!=blob,
         "new FM814 UFW identical to previous FM813 package")
    info.update({"parent_fm813_sha256":OLD_SHA,
                 "fm812_rollback_sha256":FM812_SHA,
                 "fm814_review_sha256":sha(newblob),
                 "review_identity":NEW_ID,
                 "old_identity":OLD_ID,
                 "exact_bbd1_preserved":True,
                 "same_native_instructions_as_fm813":True,
                 "source_compiled_again":False,
                 "flash_approved":False,
                 "device_access":False,
                 "runtime_drum_write_enabled":False})
    return newblob,info

def create(root=ROOT):
    root=Path(root).resolve()
    parent=root/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"/fm813.CANDIDATE.name
    out=root/"hardware/ac791n/build/beta124_fm814_distinct_identity"
    need(parent.is_file() and not parent.is_symlink(),
         "exact independently-reviewed FM813 parent FWSC missing")
    # The full FM813 UFW/JLFS, original 16 ROM and bank audit remains a
    # hard dependency: never derive FM814 from an unreviewed parent.
    checked=fm813.check(root)
    need(checked.get("fwsc_sha256")==OLD_SHA and
         checked.get("drum_bank_sha256")==BBD1_SHA,
         "FM813 independent review no longer matches pinned parent")
    new,detail=package_from_fm813(parent.read_bytes())
    need(not out.is_symlink(),"review output folder is a symlink")
    out.mkdir(parents=True,exist_ok=True)
    target=out/FILENAME
    rpt=out/REPORT
    for file in (target,rpt):
        need(not file.is_symlink(),"unsafe symlink at FM814 review output")
        if file.exists():
            if file==target:
                need(file.read_bytes()==new,
                     "existing FM814 image has different bytes; will not overwrite")
            else:
                old_report=json.loads(file.read_text())
                need(old_report==detail,
                     "existing FM814 report differs; will not overwrite")
        else:
            if file==target:
                with file.open("xb") as handle:handle.write(new)
            else:
                with file.open("x",encoding="utf-8") as handle:
                    json.dump(detail,handle,indent=2)
                    handle.write("\n")
    need(sha(target.read_bytes())==detail["fm814_review_sha256"],
         "saved review FM814 SHA mismatch")
    print("PASS: FM814 VERSION-COLLISION REVIEW PACKAGE — NO FLASH")
    print("Original FM813 SHA-256:",OLD_SHA)
    print("New FM814 SHA-256:",detail["fm814_review_sha256"])
    print("Custom 16-pad BBD1 SHA-256:",detail["custom_bbd1_sha256"])
    print("Only two native app identity bytes and UFW/JLFS CRC/identity changed")
    print("Output for INDEPENDENT REVIEW:",target)
    print("NOT FLASH APPROVED / NO MIDI / NO NOR DEVICE WRITES / NO M-UPGRADE")
    return target,detail

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package-review-only",action="store_true",required=True)
    args=p.parse_args(argv)
    try:
        create()
        return 0
    except (Stop,ValueError,OSError,ImportError,KeyError,RuntimeError) as exc:
        print("STOP FM814:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
