#!/usr/bin/env python3
"""Read-only FM816 native ELF symbol/section inventory (NOT a flash builder).

Use only after the audited beta126 --link-review Mac JieLi link. All output
is descriptive: symbol byte counts are not potential savings, and compiler
inlining/aliasing, retained references, linker padding, and flash safety gates
must be considered before ANY change. Never connects to MIDI or modifies NOR.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "hardware/ac791n/build/beta126_fm816_live_drum_review"
ELF = BUILD / "StageBK9_FM808_REVIEW_ONLY.elf"
NATIVE = BUILD / "StageBK9_FM808_APP_LINK_ONLY.bin"
REVIEW = BUILD / "Beta126_FM816_Experimental_Drum_Writer_Review.json"
SECTIONS = (".text", ".ram_text", ".data", ".bss")
HEX = re.compile(r"^[0-9a-fA-F]+$")
HEADER = re.compile(r"^\s*\d+\s+(\.\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+")

class Stop(RuntimeError):
    pass

def need(ok, message):
    if not ok:
        raise Stop("STOP FM816 ELF inventory: " + message)

def parse_sections(output):
    """GNU/JieLi objdump -h. Counts allocated section sizes, never free space."""
    found = {}
    for line in output.splitlines():
        match = HEADER.match(line)
        if not match:
            continue
        name, size, address = match.groups()
        if name in SECTIONS:
            need(name not in found, "duplicate section " + name)
            found[name] = {"bytes": int(size, 16), "vma": "0x" + address.lower()}
    need(".text" in found and ".bss" in found, "missing native ELF .text or .bss")
    for name in SECTIONS:
        found.setdefault(name, {"bytes": 0, "vma": None})
    return found

def parse_symbols(output):
    """GNU/JieLi objdump -t. No summing: aliases can share the same bytes."""
    found = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 5 or not HEX.fullmatch(parts[0]) or not HEX.fullmatch(parts[-2]):
            continue
        section = parts[-3]
        if section not in SECTIONS:
            continue
        size = int(parts[-2], 16)
        if size <= 0:
            continue
        name = parts[-1]
        if name.startswith(".") or name.startswith("_") and name in (
                "_etext", "_rt_start", "_rt_end", "_bss_start", "_bss_end"):
            continue
        found.append({"symbol": name, "section": section,
                      "bytes": size, "vma": "0x" + parts[0].lower()})
    return sorted(found, key=lambda row: (-row["bytes"], row["symbol"], row["vma"]))

def verify_provenance(review=REVIEW, native=NATIVE, elf=ELF):
    """Reject missing/mismatched source report before running offline objdump."""
    for file in (review, native, elf):
        need(file.is_file() and not file.is_symlink(),
             "missing or unsafe native-link output " + str(file))
    meta = json.loads(review.read_text(encoding="utf-8"))
    need(type(meta) is dict and meta.get("firmware_identity") == "FM-1_816"
         and meta.get("status") == "MAC JIELI LINK PASS; WRITER REVIEW ONLY"
         and meta.get("flash_approved") is False
         and meta.get("device_access") is False,
         "unverified, unsafe or stale FM816 review metadata")
    raw = native.read_bytes()
    need(len(raw) == meta.get("native_app_bytes")
         and hashlib.sha256(raw).hexdigest() == meta.get("native_sha256"),
         "linked application does not match independently reported native SHA256")
    need(raw[:4] == bytes.fromhex("04818000"),
         "native boot entry does not match expected FM816 link")
    with elf.open("rb") as handle:
        magic=handle.read(4)
    need(magic == b"\x7fELF",
         "linked output is not an ELF")
    need(type(meta.get("ram_remaining")) is int
         and type(meta.get("firmware_app_gap_bytes")) is int
         and meta["ram_remaining"] >= 3072
         and meta["firmware_app_gap_bytes"] >= 4096,
         "native review has insufficient mandated linker reserves")
    return meta

def summarize(headers, symbols, meta, top=20):
    sections = parse_sections(headers)
    ranked = parse_symbols(symbols)
    need(ranked, "no positive-size symbols found; refusing misleading inventory")
    return {
        "firmware": "FM-1_816",
        "linked_native_app_bytes": meta["native_app_bytes"],
        "free_static_ram_bytes": meta["ram_remaining"],
        "code_to_BBD1_gap_bytes": meta["firmware_app_gap_bytes"],
        "elf_sections": sections,
        "named_symbol_count": len(ranked),
        "largest_named_symbols": ranked[:top],
        "source": "actual owner Mac native JieLi ELF, inspected read-only",
        "device_access": False, "physical_writes": False,
        "caution": "Symbol sizes are attribution clues, not reclaimable savings. "
                   "Names may alias or share code; no feature has been removed."
    }

def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--json", action="store_true")
    opts = parser.parse_args(args)
    try:
        need(1 <= opts.top <= 100, "--top must be 1..100")
        meta = verify_provenance()
        # Use exactly the pinned JieLi toolchain wrapper that just linked FM816.
        sys.path.insert(0, str(ROOT / "hardware/ac791n/tools"))
        import build_beta01 as tool
        sections = tool.tc("common/bin/objdump", "-h", ELF)
        symbols = tool.tc("common/bin/objdump", "-t", ELF)
        result = summarize(sections, symbols, meta, opts.top)
        if opts.json:
            print(json.dumps(result, indent=2))
        else:
            print("FM816 LINKED ELF SIZE INVENTORY — READ ONLY")
            print("Native:", result["linked_native_app_bytes"], "bytes; free static RAM:",
                  result["free_static_ram_bytes"], "bytes")
            for name in SECTIONS:
                print("SECTION", name, result["elf_sections"][name]["bytes"], "bytes")
            print("LARGEST NAMED SYMBOLS (not guaranteed savings):")
            for row in result["largest_named_symbols"]:
                print("%7d %-10s %s" % (row["bytes"], row["section"], row["symbol"]))
            print("NOTE: symbol sizes are NOT additive; aliases, padding and inlining matter.")
            print("NO MIDI / NO USB / NO NOR / NO FIRMWARE PACKAGE / NO WRITES")
        return 0
    except (Stop, OSError, ValueError, KeyError, ImportError) as exc:
        print("STOP:", exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
