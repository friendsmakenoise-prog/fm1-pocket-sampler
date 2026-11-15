#!/usr/bin/env python3
"""B159 FM820: offline-only verified firmware package from owner-working FM819.

Never connects to an FM-1. Requires exact, owner-generated B158 Mac link
and its receipt, and the exact independently audited B156 FM819 FWSC.
Changes the plaintext executable only, rebuilds JLFS/UFW CRCs, and checks
the original boot/OTA/VM/drum/sample regions before emitting a review ZIP.
No Companion 1.3.10 exists at this stage. DO NOT FLASH this candidate.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "hardware/ac791n/tools")]
import beta156_fm819_reviewed_package as b156
import beta158_fm820_fx_context_seq_glow_review as b158
import beta124_fm814_distinct_identity as fm814
import beta124_fm813_readonly_drum_bridge as bridge
import beta126_fm816_drum_writer as original
import stageaz_fwsc as fw
import stagebe_package as be
import beta136_fm816_mpc_review as guard

PARENT_ID = b"FM-1_819"
TARGET_ID = b"FM-1_820"
NATIVE_ID = b"FM-1_994"
PARENT_FWSC_SHA = "cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3"
PARENT_APP_SHA = "5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7"
SOURCE_SHA = "a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e"
PARENT_BYTES = 346000
NEW_BYTES = 346016
FREE_RAM = 10896
BBD1_GAP = 5952
FWSC_BYTES = 699956
LINK_DIR = b158.DEST / ("source-" + SOURCE_SHA)
SOURCE_PATH = LINK_DIR / b158.SOURCE_NAME
NATIVE_PATH = LINK_DIR / original.LINKED
LINK_RECEIPT = LINK_DIR / "Beta158_FX_Context_Link_Review.json"
FM819_FWSC = b156.DEST / ("fwsc-" + PARENT_FWSC_SHA) / b156.TRIAL_NAME
DEST = ROOT / "hardware/ac791n/build/beta159_fm820_reviewed_package"
FWSC_NAME = "FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT_NAME = "Beta159_FM820_Reviewed_Package.json"


class Stop(RuntimeError):
    pass


def need(ok, msg):
    if not ok:
        raise Stop("STOP B159 FM820 package: " + msg)


def sha(raw):
    return guard.sha(raw)


def safe_read(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(),
         "required owner-generated input missing or unsafe: " + str(path))
    return path.read_bytes()


def linked_b158():
    """Authenticate the actual B158 Mac-link bytes; NEVER invent its SHA."""
    need(not any(p.is_symlink() for p in
         (b158.DEST, LINK_DIR, SOURCE_PATH, NATIVE_PATH, LINK_RECEIPT)),
         "B158 link input is a symlink")
    source = safe_read(SOURCE_PATH)
    native = safe_read(NATIVE_PATH)
    receipt = json.loads(safe_read(LINK_RECEIPT).decode("utf-8"))
    need(type(receipt) is dict and sha(source) == SOURCE_SHA and
         receipt.get("source_sha256") == SOURCE_SHA and
         receipt.get("format") ==
           "B158 FM820 FX CONTEXT RETURN + SEQUENCER QUANTIZE GLOW REVIEW" and
         receipt.get("status") ==
           "JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC" and
         receipt.get("parent_fm819_source_sha256") == b158.PARENT_SHA and
         receipt.get("parent_fm819_native_sha256") == PARENT_APP_SHA and
         receipt.get("future_trial_identity") == TARGET_ID.decode("ascii") and
         receipt.get("mixer_fx_cycle") == "MIXER > DELAY > CRUSH > MIXER" and
         receipt.get("drum_fx_cycle") == "DRUM > DELAY > CRUSH > DRUM" and
         receipt.get("sequencer_fx_button") == "APPLY QUANTIZE (not effects shortcut)" and
         receipt.get("sequencer_fx_dark_when_tools_open") is True and
         receipt.get("sequencer_fx_dark_when_recording_or_countin") is True and
         receipt.get("glow_ns_unchanged") == 6000 and
         receipt.get("native_timer5_single_scanner_unchanged") is True and
         receipt.get("audio_save_load_usb_project_unchanged") is True and
         receipt.get("flash_approved") is False and
         receipt.get("device_access") is False and
         receipt.get("physical_writes") is False,
         "B158 exact-source provenance, FX/LED guarantees or review-only status changed")
    native_sha = receipt.get("native_sha256")
    need(type(native_sha) is str and
         re.fullmatch("[0-9a-f]{64}", native_sha) is not None and
         native_sha == sha(native) and
         len(native) == NEW_BYTES and len(native) % 4 == 0 and
         native[:4] == bytes.fromhex("04818000") and
         receipt.get("native_app_bytes") == NEW_BYTES and
         receipt.get("free_static_ram") == FREE_RAM and
         receipt.get("gap_to_BBD1") == BBD1_GAP and
         receipt.get("delta_app_bytes_vs_FM819") == 16 and
         receipt.get("delta_ram_free_vs_FM819") == 0 and
         receipt.get("delta_bank_gap_vs_FM819") == -16 and
         receipt.get("dim_irq_symbol_section") in (".bss", ".data") and
         original.BASE - original.APP - len(native) == BBD1_GAP and
         len(native) <= original.MAX_LINKED and
         native.count(NATIVE_ID) == 2 and
         native.count(PARENT_ID) == 0 and native.count(TARGET_ID) == 0 and
         native.count(original.MARK) == 1 and
         native.count(bridge.BRIDGE_MARK) == 1,
         "real linked FM820 native SHA, memory, identity or protected transports differ")
    return source, native, receipt


def verified_fm819_parent():
    """Require EXACT physical-owner FM819 image and exact B155 native ancestry."""
    raw = safe_read(FM819_FWSC)
    _, parent_native, _ = b156.linked_b155()
    need(len(raw) == FWSC_BYTES and sha(raw) == PARENT_FWSC_SHA and
         len(parent_native) == PARENT_BYTES and
         sha(parent_native) == PARENT_APP_SHA and
         parent_native.count(NATIVE_ID) == 2,
         "owner-working FM819 FWSC SHA/length or B155 native ancestry mismatch")
    _, parts = fw.parse(raw, PARENT_ID.decode("ascii"))
    need(len(parts) == 8 and len(parts[0]["raw"]) == fw.FLASH,
         "FM819 UFW identity, member CRCs or eight-member layout changed")
    plain = fw.decrypt_flash(parts[0]["raw"])
    parent_ret = parent_native.replace(NATIVE_ID, PARENT_ID)
    need(plain[original.APP:original.APP+len(parent_ret)] == parent_ret and
         plain[original.APP+len(parent_ret):original.BASE] ==
           b"\xff" * (original.BASE-original.APP-len(parent_ret)) and
         sha(plain[original.BASE:original.BANK_END]) == fm814.BBD1_SHA,
         "FM819 app/FF gap or original BBD1 16-pad bank differs from known good")
    rows = be.section_rows(plain)
    need(rows["app"]["offset"] == original.APP-0x4000 and
         rows["app"]["length"] == original.END-original.APP and
         rows["cfg"]["offset"] == original.END-0x4000 and
         rows["vm"]["offset"] == 0x93000 and
         rows["vm"]["length"] == 0x56000 and
         fw.crc(plain[original.APP:original.END]) == rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:original.END+be.CFG_LEN]) == rows["area"]["data_crc"],
         "parent FM819 JLFS ownership, layout or data CRC differs")
    return raw, parts, plain, rows, parent_native


def splice_plain(plain, old_native, new_native):
    """Pure transformation: app-only swap, preserved original sound bank."""
    need(len(plain) == fw.FLASH, "parent plaintext flash length changed")
    need(len(old_native) == PARENT_BYTES and len(new_native) == NEW_BYTES and
         original.APP+len(new_native) <= original.BASE-original.LINK_GAP,
         "new app size exceeds reserved BBD1 separation")
    need(old_native.count(NATIVE_ID) == 2 and
         new_native.count(NATIVE_ID) == 2 and
         old_native.count(PARENT_ID) == new_native.count(TARGET_ID) == 0,
         "native executable identity markers not exactly two")
    old_app = old_native.replace(NATIVE_ID, PARENT_ID)
    new_app = new_native.replace(NATIVE_ID, TARGET_ID)
    need(plain[original.APP:original.APP+len(old_app)] == old_app and
         plain[original.APP+len(old_app):original.BASE] ==
             b"\xff" * (original.BASE-original.APP-len(old_app)),
         "FM819 parent executable or blank app margin not authenticated")
    result = bytearray(plain)
    result[original.APP:original.BASE] = (
        new_app + b"\xff" * (original.BASE-original.APP-len(new_app)))
    need(len(result) == fw.FLASH and
         result[:original.APP] == plain[:original.APP] and
         result[original.BASE:] == plain[original.BASE:] and
         result[original.APP:original.APP+len(new_app)] == new_app and
         result[original.APP+len(new_app):original.BASE] == b"\xff" * BBD1_GAP,
         "unexpected change outside app (boot, sample, BBD1, VM or OTA)")
    return bytes(result)


def package(parent_fwsc, parent_parts, plain, parent_rows, old_native, native):
    image = bytearray(splice_plain(plain, old_native, native))
    fw.set_jlfs_crc(image, 0x4020, image[original.APP:original.END])
    fw.set_jlfs_crc(image, 0x4000, image[0x4020:original.END+be.CFG_LEN])
    new_plain = bytes(image)
    rows = be.section_rows(new_plain)
    need(all(rows[k][field] == parent_rows[k][field]
             for k in ("area", "app", "cfg", "vm")
             for field in ("offset", "length")) and
         fw.crc(new_plain[original.APP:original.END]) == rows["app"]["data_crc"] and
         fw.crc(new_plain[0x4020:original.END+be.CFG_LEN]) == rows["area"]["data_crc"] and
         new_plain[:0x4000] == plain[:0x4000] and
         new_plain[0x4040:original.APP] == plain[0x4040:original.APP] and
         new_plain[original.BASE:] == plain[original.BASE:],
         "JLFS data CRC, row geometry or protected flash bytes changed")
    header, _ = fw.parse(parent_fwsc, PARENT_ID.decode("ascii"))
    result = fw.rewrap(parent_fwsc, header, fw.encrypt_flash(new_plain),
                       TARGET_ID.decode("ascii"))
    _, members = fw.parse(result, TARGET_ID.decode("ascii"))
    decoded = fw.decrypt_flash(members[0]["raw"])
    need(len(result) == len(parent_fwsc) == FWSC_BYTES and
         decoded == new_plain and
         [p["raw"] for p in members[1:]] ==
           [p["raw"] for p in parent_parts[1:]] and
         sha(decoded[original.BASE:original.BANK_END]) == fm814.BBD1_SHA and
         decoded[original.APP:original.APP+len(native)].count(TARGET_ID) == 2 and
         decoded[original.APP:original.APP+len(native)].count(PARENT_ID) == 0,
         "reopened FM820 FWSC CRC/identity, other UFW members or drum bank differs")
    return result


def build():
    _, native, link = linked_b158()
    parent, parts, plain, rows, old_native = verified_fm819_parent()
    result = package(parent, parts, plain, rows, old_native, native)
    digest = sha(result)
    out = DEST / ("fwsc-" + digest)
    need(not any(x.is_symlink() for x in (DEST, DEST.parent, out)),
         "unsafe package output directory")
    out.mkdir(parents=True, exist_ok=True)
    target = out / FWSC_NAME
    guard.safe_write(target, result)
    report = {
        "format": "B159 FM820 VERIFIED OFFLINE PACKAGE - REVIEW ONLY",
        "status": "CRC/SHA VERIFIED; NOT APPROVED TO FLASH",
        "identity": "FM-1_820",
        "source_b158_sha256": SOURCE_SHA,
        "native_b158_sha256": sha(native),
        "native_app_bytes": NEW_BYTES,
        "free_static_ram": link["free_static_ram"],
        "gap_to_BBD1": link["gap_to_BBD1"],
        "parent_fm819_firmware_sha256": PARENT_FWSC_SHA,
        "parent_fm819_native_sha256": PARENT_APP_SHA,
        "preserved_bbd1_sha256": fm814.BBD1_SHA,
        "firmware_sha256": digest,
        "firmware_bytes": len(result),
        "candidate_fwsc": str(target.relative_to(ROOT)),
        "mixer_fx_cycle": "MIXER > DELAY > CRUSH > MIXER",
        "drum_fx_cycle": "DRUM > DELAY > CRUSH > DRUM",
        "sequencer_fx_action": "APPLY QUANTIZE",
        "companion_required_identity": "FM-1_820",
        "companion_must_pin_fwsc_sha256": digest,
        "preserve_offline_archive_versions": ["FM-1_816", "FM-1_817", "FM-1_818", "FM-1_819"],
        "matching_complete_companion_required_before_trial": True,
        "flash_approved": False,
        "device_access": False,
        "physical_writes": False,
        "power_cut_stress": "deferred",
    }
    data = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    guard.safe_write(out / REPORT_NAME, data)
    zip_path = DEST / ("fwsc-" + digest + ".zip")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, contents in ((FWSC_NAME, result), (REPORT_NAME, data)):
            info = zipfile.ZipInfo(name, (2026, 11, 15, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, contents)
    guard.safe_write(zip_path, buffer.getvalue())
    with zipfile.ZipFile(io.BytesIO(zip_path.read_bytes())) as z:
        need(z.namelist() == [FWSC_NAME, REPORT_NAME] and
             z.read(FWSC_NAME) == result and
             json.loads(z.read(REPORT_NAME)) == report,
             "review ZIP failed complete readback")
    print("PASS B159 FM820 SHA/CRC VERIFIED — PACKAGE REVIEW ONLY")
    print(" Parent FM819 FWSC SHA256:", PARENT_FWSC_SHA)
    print(" Mac-linked B158 native SHA256:", sha(native))
    print(" FM820 candidate SHA256:", digest)
    print(" REVIEW ZIP FOR INDEPENDENT AUDIT:", zip_path.relative_to(ROOT))
    print("HOLD FLASH: matching COMPLETE FM820 Companion required first")
    print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", action="store_true",
                        help="explicitly create offline FM820 review FWSC + ZIP")
    args = parser.parse_args(argv)
    if not args.package:
        parser.error("--package is required: link review alone cannot produce FWSC")
    try:
        build()
        return 0
    except (Stop, b156.Stop, guard.Stop, ValueError, RuntimeError, OSError,
            ImportError, TypeError, KeyError, zipfile.BadZipFile) as exc:
        print("STOP:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
