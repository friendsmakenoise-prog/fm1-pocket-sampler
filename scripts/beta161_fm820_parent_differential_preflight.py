#!/usr/bin/env python3
"""B161: strict, READ-ONLY FM819 -> FM820 parent differential preflight.

Reads only existing COMPLETE Companion 1.3.9/1.3.10 app resources.
Does NOT connect to the FM-1, stage/copy firmware, launch M-UPGRADE,
or approve the actual firmware installation.

Authenticates both exact owner-built FWSC images, rebuilds the expected
FM820 UFW byte-for-byte from actual FM819 + reviewed FM820 native code,
and fails if ANY unexpected flash, drum, VM, boot or UFW byte differs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "companion")]
import install_beta160_fm820_complete_companion_v1310 as complete
import stageaz_fwsc as fw
import stagebe_package as be

APP = be.APP
BASE = 0x5A000
BANK_END = 0x92000
PARENT_BYTES = complete.prior.NATIVE_BYTES
NEW_BYTES = complete.NATIVE_BYTES
PARENT_HASH = complete.prior.FW_SHA
NEW_HASH = complete.FW_SHA
BANK_HASH = complete.BANK_SHA

class Stop(RuntimeError):
    pass

def need(ok, why):
    if not ok:
        raise Stop("STOP B161 FM820 parent differential: " + why)

def safe_read(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(),
         "missing or symlinked installed Companion firmware: " + str(path))
    return path.read_bytes()

def compare_plain(old, new):
    """Pure, byte-exact allowable-change model: app code and 2 JLFS CRCs."""
    need(len(old) == len(new) == fw.FLASH,
         "decrypted plaintext flash size or layout changed")
    need((APP, be.CFG, BASE, BANK_END) == (0x4120, 0x920dc, 0x5a000, 0x92000),
         "fixed manufacturer JLFS / BBD1 geometry drift")
    need(BASE - APP - NEW_BYTES == complete.GAP and
         complete.GAP >= 4096 and NEW_BYTES - PARENT_BYTES == 16,
         "native code bank separation or growth differs from owner link")
    old_app = old[APP:APP+PARENT_BYTES]
    new_app = new[APP:APP+NEW_BYTES]
    need(old_app[:4] == new_app[:4] == bytes.fromhex("04818000"),
         "native JieLi entry bytes changed")
    need(old_app.count(b"FM-1_819") == 2 and
         new_app.count(b"FM-1_820") == 2 and
         old_app.count(b"FM-1_820") == new_app.count(b"FM-1_819") == 0,
         "old/new executable identity markers differ")
    need(old[APP+PARENT_BYTES:BASE] == b"\xff"*(BASE-APP-PARENT_BYTES),
         "known-good FM819 app gap was not blank")
    need(new[APP+NEW_BYTES:BASE] == b"\xff"*complete.GAP,
         "FM820 bank gap was not blank")
    expected = bytearray(old)
    expected[APP:BASE] = new_app + b"\xff"*(BASE-APP-len(new_app))
    # Precisely the two JLFS file CRC pairs required by real app edit.
    fw.set_jlfs_crc(expected, 0x4020, expected[APP:be.CFG])
    fw.set_jlfs_crc(expected, 0x4000,
                    expected[0x4020:be.CFG+be.CFG_LEN])
    need(bytes(expected) == new,
         "unexpected decoded flash difference outside approved app+JLFS CRC")
    old_crc = old[0x4000:0x4004] + old[0x4020:0x4024]
    new_crc = new[0x4000:0x4004] + new[0x4020:0x4024]
    changed_code = sum(a != b for a,b in zip(old[APP:BASE],new[APP:BASE]))
    need(old_crc != new_crc and changed_code > 0,
         "no actual native code or JLFS checksum change")
    need(old[:0x4000] == new[:0x4000] and
         old[BASE:] == new[BASE:] and
         old[0x4004:0x4020] == new[0x4004:0x4020] and
         old[0x4024:APP] == new[0x4024:APP],
         "boot/config/VM/drum/storage or JLFS header metadata changed")
    return {
        "parent_native_app_bytes": PARENT_BYTES,
        "fm820_native_app_bytes": NEW_BYTES,
        "native_growth_bytes": NEW_BYTES-PARENT_BYTES,
        "free_static_ram_bytes": 10896,
        "gap_to_original_bbd1_bytes": BASE-APP-NEW_BYTES,
        "changed_plaintext_app_bytes": changed_code,
        "jlfs_header_crc_bytes_recomputed": [hex(x) for x in
            (0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023)],
        "other_plaintext_flash_bytes_unchanged": True,
    }

def audit():
    need(complete.SOURCE != complete.DEST,
         "complete Companion source and destination must be separate")
    # The same complete-app source/routing verification as Beta160 --check,
    # using the already installed, signed-in-place FM820 asset.
    candidate_path = complete.resource_path(complete.DEST)
    src,dst,meta,changes,raw,report = complete.inspect(
        source=complete.SOURCE, dest=complete.DEST, firmware=candidate_path)
    need(dst.is_dir(), "complete Companion 1.3.10 not installed")
    complete.verify(src,dst,meta,changes,raw)
    old_source = complete.prior.resource_path(src)
    old_kept = complete.prior.resource_path(dst)
    old = safe_read(old_source)
    need(old == safe_read(old_kept),
         "FM819 retained firmware resource is not byte-identical to 1.3.9")
    need(old == complete.prior.verified_firmware(old_source) and
         len(old) == complete.prior.FW_BYTES and
         complete.sha(old) == PARENT_HASH,
         "FM819 owner-proven original FWSC hash/identity does not match")
    new = safe_read(candidate_path)
    need(new == raw == complete.verified_firmware(candidate_path) and
         len(new) == complete.FW_BYTES and
         complete.sha(new) == NEW_HASH,
         "FM820 installed candidate FWSC bytes differ from B159-reviewed image")
    logical_old,members_old = fw.parse(old, complete.prior.NEW_ID)
    logical_new,members_new = fw.parse(new, complete.NEW_ID)
    need(len(members_old) == len(members_new) == 8 and
         len(members_old[0]["raw"]) == len(members_new[0]["raw"]) == fw.FLASH and
         [m["raw"] for m in members_old[1:]] ==
         [m["raw"] for m in members_new[1:]],
         "ancillary UFW members or FWSC package geometry changed")
    old_plain = fw.decrypt_flash(members_old[0]["raw"])
    new_plain = fw.decrypt_flash(members_new[0]["raw"])
    detail = compare_plain(old_plain,new_plain)
    need(complete.sha(old_plain[BASE:BANK_END]) ==
         complete.sha(new_plain[BASE:BANK_END]) == BANK_HASH,
         "original 16-pad BBD1 bank differs from physical FM819")
    for item in (old_plain,new_plain):
        rows = be.section_rows(item)
        need(fw.crc(item[APP:be.CFG]) == rows["app"]["data_crc"] and
             fw.crc(item[0x4020:be.CFG+be.CFG_LEN]) == rows["area"]["data_crc"] and
             rows["app"]["length"] == be.CFG-APP and
             rows["app"]["offset"] == APP-0x4000 and
             rows["cfg"]["offset"] == be.CFG-0x4000 and
             rows["vm"]["offset"] == 0x93000 and
             rows["vm"]["length"] == 0x56000,
             "JLFS row format, data CRC or VM descriptor drift")
    # Reconstruct *every FWSC byte* from authenticated parent, using the
    # exact approved native executable and only the two required JLFS CRCs.
    expected_plain = bytearray(old_plain)
    expected_plain[APP:BASE] = new_plain[APP:BASE]
    fw.set_jlfs_crc(expected_plain,0x4020,expected_plain[APP:be.CFG])
    fw.set_jlfs_crc(expected_plain,0x4000,
                    expected_plain[0x4020:be.CFG+be.CFG_LEN])
    reconstructed = fw.rewrap(
        old,logical_old,fw.encrypt_flash(bytes(expected_plain)),complete.NEW_ID)
    need(reconstructed == new,
         "complete FM820 FWSC differs from parent-derived UFW rewrap")
    return {
        "status": "PASS B161 READ-ONLY PARENT DIFFERENTIAL; NOT FLASH APPROVED",
        "companion": complete.DISPLAY,
        "parent_identity": complete.prior.NEW_ID,
        "candidate_identity": complete.NEW_ID,
        "parent_fwsc_sha256": PARENT_HASH,
        "candidate_fwsc_sha256": NEW_HASH,
        "native_sha256": complete.NATIVE_SHA,
        "original_bbd1_sha256": BANK_HASH,
        "preserved_other_ufw_members": 7,
        "full_fwsc_byte_reconstruction_from_parent": True,
        "companion_ast_and_current_writer_guards_passed": True,
        "flash_approved": False,
        "hardware_access": False,
        "usb_midi_nor_or_updater": False,
        **detail,
    }

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",
                        help="read-only installed Companion and firmware differential")
    args = parser.parse_args(argv)
    if not args.check:
        parser.error("--check required; this script has no flash or staging mode")
    try:
        report = audit()
        print(json.dumps(report,indent=2,sort_keys=True))
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
        return 0
    except (Stop,complete.Stop,complete.prior.Stop,ValueError,OSError,
            ImportError,KeyError,RuntimeError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
