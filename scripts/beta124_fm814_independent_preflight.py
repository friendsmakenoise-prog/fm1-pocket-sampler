#!/usr/bin/env python3
"""Independent FM814 UFW/JLFS/BBD1/manual-trial version bump audit.

Rereads original independently-approved FM813 and new FM814 outputs.
Verifies only the TWO compiled identity bytes changed in the
native application, two JLFS data/header CRC rows updated, and
UFW wrapper identity/flash entry checksums changed legitimately.
Never runs an updater, opens MIDI or modifies any device.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta124_fm813_independent_preflight as oldcheck
import beta124_fm814_distinct_identity as version
import bboy_beta124_drum_bank as drums

class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP FM814 independent preflight: "+msg)
def sha(b):return hashlib.sha256(b).hexdigest()

def check(root=ROOT):
    root=Path(root).resolve()
    olddir=root/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"
    newdir=root/"hardware/ac791n/build/beta124_fm814_distinct_identity"
    base=olddir/oldcheck.CANDIDATE.name
    candidate=newdir/version.FILENAME
    report=newdir/version.REPORT
    for file in (base,candidate,report):
        need(file.is_file() and not file.is_symlink(),
             "missing/symlinked original or candidate: "+str(file))
    report_json=json.loads(report.read_text(encoding="utf-8"))
    original=base.read_bytes()
    updated=candidate.read_bytes()
    need(sha(original)==version.OLD_SHA and
         report_json.get("parent_fm813_sha256")==version.OLD_SHA,
         "FM813 audited parent SHA changed")
    need(sha(updated)==report_json.get("fm814_review_sha256") and
         len(updated)==len(original),
         "FM814 candidate checksum or envelope size mismatched")
    need(report_json.get("fm812_rollback_sha256")==version.FM812_SHA and
         report_json.get("exact_bbd1_preserved") is True and
         report_json.get("same_native_instructions_as_fm813") is True and
         report_json.get("source_compiled_again") is False and
         report_json.get("flash_approved") is False and
         report_json.get("device_access") is False and
         report_json.get("runtime_drum_write_enabled") is False,
         "FM814 package report does not guarantee review-only identity-only transform")
    orig_logical,old_members=fw.parse(original,version.OLD_ID)
    new_logical,new_members=fw.parse(updated,version.NEW_ID)
    need(len(old_members)==len(new_members)==8 and
         [m["raw"] for m in old_members[1:]]==
         [m["raw"] for m in new_members[1:]],
         "manufacturer UFW auxiliary members changed")
    oldflash=fw.decrypt_flash(old_members[0]["raw"])
    newflash=fw.decrypt_flash(new_members[0]["raw"])
    need(len(oldflash)==len(newflash)==fw.FLASH and
         newflash[:0x4000]==oldflash[:0x4000] and
         newflash[be.CFG:]==oldflash[be.CFG:],
         "bootloader, manufacturer cfg/VM or NOR tail changed")
    oldrows=be.section_rows(oldflash)
    newrows=be.section_rows(newflash)
    need(oldrows.keys()==newrows.keys() and
         all(oldrows[k][x]==newrows[k][x] for k in oldrows
             for x in ("name","offset","length","attr")),
         "JLFS descriptor names/offsets/sizes/attributes changed")
    oldapp=oldflash[version.APP_START:version.APP_END]
    newapp=newflash[version.APP_START:version.APP_END]
    need(fw.crc(oldapp)==oldrows["app"]["data_crc"] and
         fw.crc(newapp)==newrows["app"]["data_crc"] and
         fw.crc(oldflash[0x4020:be.CFG+be.CFG_LEN])==
         oldrows["area"]["data_crc"] and
         fw.crc(newflash[0x4020:be.CFG+be.CFG_LEN])==
         newrows["area"]["data_crc"],
         "JLFS CRCs not both valid")
    prior=oldapp[:version.LINKED_BYTES]
    current=newapp[:version.LINKED_BYTES]
    need(prior.count(version.BEFORE)==2 and
         current.count(version.AFTER)==2 and
         current.count(version.BEFORE)==0 and
         current==prior.replace(version.BEFORE,version.AFTER),
         "application instructions changed beyond EXACTLY two identity strings")
    need(oldapp[version.LINKED_BYTES:]==newapp[version.LINKED_BYTES:],
         "app tail differs (16-drum kit or padding modified)")
    oldbank=oldflash[version.BANK_START:version.BANK_END]
    newbank=newflash[version.BANK_START:version.BANK_END]
    need(oldbank==newbank and sha(newbank)==version.BBD1_SHA and
         len(drums.inspect_image(newbank)["pads"])==16,
         "embedded BBD1 CRC or audio bytes changed")
    # Required exact single-Kick evidence against pinned original 16
    # ROM drums, without trusting the package builder's "preserved" flag.
    reference=drums.canonical_samples(
        root/"hardware/ac791n/reference/FM793_verified_source.c")
    drums_meta=drums.inspect_image(newbank)
    changed=[i for i,pad in enumerate(drums_meta["pads"])
             if pad["sha256"]!=sha(reference.samples[i])]
    need(changed==[7],
         "candidate edited voices are not exactly physical Key 01 Kick")
    for i in range(16):
        # Count only inside compiled native app. BBD1 itself ALSO
        # contains the original sounds on the other 15 pads.
        need(current.count(reference.samples[i])==1,
             "original fallback drum ROM audio missing/duplicated voice "+str(i))
    header_allowed={0x4000,0x4001,0x4002,0x4003,
                    0x4020,0x4021,0x4022,0x4023}
    text_allow={version.APP_START+i for i,(a,b) in
                enumerate(zip(prior,current)) if a!=b}
    need(len(text_allow)==2,
         "FM814 app changed an unexpected number of identity bytes")
    observed={i for i,(a,b) in enumerate(zip(oldflash,newflash)) if a!=b}
    need(observed<=header_allowed|text_allow and
         text_allow<=observed,
         "independent decoded flash diff outside 2 identity bytes plus 2 JLFS headers")
    need(report_json.get("modified_identity_byte_offsets")==
         [hex(i) for i in sorted(text_allow)],
         "review report identity byte offsets do not match audited diff")
    parent_file=root/"hardware/ac791n/build/beta123_dx7_bass_nor"/oldcheck.FM812.name
    need(parent_file.is_file() and not parent_file.is_symlink() and
         sha(parent_file.read_bytes())==version.FM812_SHA,
         "working FM812 exact rollback firmware missing")
    print("PASS INDEPENDENT FM814 DISTINCT-IDENTITY REVIEW PREFLIGHT")
    print("Original FM813 FWSC SHA256:",sha(original))
    print("FM814 review-only FWSC SHA256:",sha(updated))
    print("Only two native program identity bytes changed:",*[hex(i) for i in sorted(text_allow)])
    print("Custom BBD1 16 drum samples byte-exact SHA256:",sha(newbank))
    print("Original 16 embedded ROM fallbacks byte-exact; physical Kick01 only customised")
    print("Protected UFW, manufacturer bootloader, CFG, VM, JLFS app geometry unchanged")
    print("Updated CRC16 of 2 JLFS files; UFW CRCs/identity valid")
    print("NO RECOMPILATION / NO FLASH APPROVED / NO DEVICE ACCESSED")
    return {"fm814_sha256":sha(updated),
            "fm813_sha256":sha(original),
            "original_roms_preserved":True,
            "app_tail_unchanged":True,
            "custom_image_sha256":sha(newbank),
            "flash_approved":False,
            "review_only":True}

def main():
    try:
        check()
        return 0
    except (RuntimeError,ValueError,OSError,KeyError,ImportError) as e:
        print("STOP FM814 independent:",e,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
