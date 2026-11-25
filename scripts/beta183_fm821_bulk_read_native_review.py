#!/usr/bin/env python3
"""B183 firmware-side transfer review gates — NEVER builds or flashes FWSC.

Model actual *known* linked B176 FM821 app bytes and hard limits, verify
unchanged B126/B174 read and restore services, and record missing proof for
271-byte USB MIDI Tx, linked code size, code/recovery. No --force option.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT/"hardware/ac791n/project"
APP_START=0x4120
BBD1_START=0x5A000
APP_BYTES_B176=347152
MIN_BANK_GAP=4096
MIN_FREE_RAM=3072
RAM_FREE_B176=10592
OLD_ACK_FRAMED=79
BULK_ACK_FRAMED=271
LEGACY_DRUM_REPLIES=14336
B183_DRUM_REPLIES=3584
# Pin unchanged legacy sources by original reviewed Git blob, not filename.
ORIGINAL_LEGACY_BLOBS={
    "beta126_drum_wire_core.h":
        "3ec2a918ddd020b4645eafad7ceedccd79b1c5ad",
    "beta174_drum_restore_service.c":
        "2aaa54733892f9c212585adc0c41063e07e829ed",
    # B174 0x06 is the EXISTING restore-authorisation lease;
    # a new drum bulk reader MUST NOT reuse this namespace.
    "beta174_restore_auth_service.c":
        "f3fb20a6377cf5c3e1d2abf3767f0c9a4a26e6eb",
}

class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP B183 nonflashable native audit: "+why)

def blob_hash(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def check_sources(root=ROOT):
    project=Path(root)/"hardware/ac791n/project"
    for name,pinned in ORIGINAL_LEGACY_BLOBS.items():
        path=project/name
        need(path.is_file() and not path.is_symlink(),
             "original signed-restore service missing: "+name)
        need(blob_hash(path.read_bytes())==pinned,
             "legacy 0x05/0x06 drum/restore lease source was changed: "+name)
    legacy_auth=(project/"beta174_restore_auth_service.c").read_text()
    need("frame[3]!=0x06u" in legacy_auth and
         "out[4]=0x06u" in legacy_auth,
         "the already-installed USB06 restore-lease ownership changed")
    core=(project/"beta183_drum_bulk_read_core.h").read_text()
    adapter=(project/"beta183_drum_bulk_native_review.inc").read_text()
    host=(Path(root)/"companion/bboy_beta183_drum_bulk_wire.py").read_text()
    need(
        "#define B183_BLOCK 128u" in core and
        "req[3]!=0x07u" in core and
        "out[4]=0x07u" in core and
        "frame[3]!=0x07u" in adapter and
        "#define B183_SECTORS 56u" in core and
        "#define B183_BLOCKS_PER_SECTOR 32u" in core and
        "#define B183_READ_REPLY (15u+2u*B183_BLOCK)" in core and
        "op!=B183_CAPS && op!=B183_READ128" in core and
        "B183_BASE+(uint32_t)sector*B183_SECTOR_SIZE" in core and
        "#ifndef B183_NATIVE_TX_271_AUDITED" in adapter and
        "#ifndef B183_EXISTING_B126_HAL_AUDITED" in adapter and
        "b126_flash_read(" in adapter and
        "ota_wire_send(" in adapter and
        "PREFIX=b\"\\x7d\\x42\\x42\\x07\"" in host and
        "BLOCK=128" in host,
        "new 0x07 wire/header/Tx hard gate or original flash NOR read changed")
    return True

def model():
    gap=BBD1_START-APP_START-APP_BYTES_B176
    room=gap-MIN_BANK_GAP
    need(gap==4816 and room==720 and RAM_FREE_B176>=MIN_FREE_RAM,
         "original proven B176 FM821 link/range/RAM baseline drift")
    return {
        "schema":"BBOY-FM821-B183-NATIVE-BULK-READ-REVIEW-V1",
        "status":"PASS SOURCE REVIEW ONLY - FWSC LINK AND FLASH BLOCKED",
        "authorised_goal":"prototype firmware-side drum transfer redesign",
        "original_firmware":"FM-1_821",
        "new_0x07_read_only_namespace":True,
        "legacy_0x05_write_restore_preserved_by_hash":True,
        "legacy_0x06_restore_authorisation_preserved_by_hash":True,
        "new_0x07_native_namespace_ambiguity_scanned_in_full_linked_source":False,
        "original_32byte_physical_read_adapter":True,
        "drum_original_unique_bytes":56*4096,
        "full_double_read_drum_bytes":56*4096*2,
        "old_drum_read_replies":LEGACY_DRUM_REPLIES,
        "new_drum_read_replies_if_native_128B_is_proven":B183_DRUM_REPLIES,
        "read_reply_reduction_percent":75.0,
        "old_framed_USB_MIDI_ACK_bytes":OLD_ACK_FRAMED,
        "new_framed_USB_MIDI_ACK_bytes":BULK_ACK_FRAMED,
        "new_271B_ota_tx_compatible_verified":False,
        "original_B176_linked_app_bytes":APP_BYTES_B176,
        "original_B176_BBD1_gap_bytes":gap,
        "required_BBD1_gap_bytes":MIN_BANK_GAP,
        "additional_app_growth_without_space_harvest_bytes":room,
        "new_native_link_completed":False,
        "new_native_app_bytes_known":False,
        "new_static_RAM_free_verified":False,
        "required_static_RAM_free_bytes":MIN_FREE_RAM,
        "bootloader_independent_recovery_proven":False,
        "exact_owner_custom_BBD1_preserved":True,
        "already_flashable":False,
        "FWSC_created":False,
        "device_access":False,
        "physical_speedup_measured":False,
        "B177_ROM_light_flash_approved":False,
        "next_work_required":[
            "prove the real USB-MIDI OTA transmitter supports 271-byte SYSEX",
            "link against pinned owner B176/B182 native review source only",
            "confirm app BBD1 gap >=4096 and static RAM free >=3072",
            "prove independently recoverable bootloader path for owner's FM-1",
            "run read-only 0x07 and legacy 0x05 virtual/hardware tests",
            "only then consider flashable firmware under separate review"
        ],
    }

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",action="store_true",
                   help="read-only source contract and native budget")
    args=p.parse_args(argv)
    try:
        check_sources()
        print(json.dumps(model(),indent=2,sort_keys=True))
        return 0
    except (Stop,OSError,ValueError,TypeError,KeyError) as e:
        print("STOP:",e,file=sys.stderr)
        print("No firmware built/flashed. Original FM821 unchanged.",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
