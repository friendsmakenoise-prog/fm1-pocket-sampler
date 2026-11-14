#!/usr/bin/env python3
"""Read-only Beta147 owner-linked ELF inspection; NEVER flash or write device.

This records *evidence* for later human review. It DOES NOT establish NOR/XIP
interrupt safety, IRQ63 vector ownership, fault-handler behaviour or timing.
No compilation, firmware packaging, USB, MIDI, NOR, or local file writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review"
SOURCE_HASH = {
    "irq": "5c19efe73b289ba0b01ac61a825eab3856097f129b2e49bfb820d269311a20ac",
    "combined": "a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd",
}
TICK = "fm1_input_tick"
ISR = "bb145_timer5_irq"
EXTRA = ("fm1_fault", "fm1_fault_c", "fm1_irq_init", "fm1_irq_attach",
         "fm1_input_scan", "fm1_timer5_start", "fm1_timer5_ack")
DANGER = ("fm1__frame", "fm1__keys", "fm1__key", "fm1__sr_word",
          "fm1__sr_bit", "fm1__sr_latch", "fm1__led_lines", "fm1__rows")
LABEL = re.compile(r"^\\s*[0-9a-fA-F]+\\s+<([^>]+)>:\\s*$")


class Stop(RuntimeError):
    pass


def need(ok: bool, why: str) -> None:
    if not ok:
        raise Stop("STOP B147 READ-ONLY ELF audit: " + why)


def sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def files_for(which: str):
    need(which in SOURCE_HASH, "unknown or unsupported variant")
    d = BASE / which / ("source-" + SOURCE_HASH[which])
    paths = {
        "source": d / ("B147_FM816_" + which + "_REVIEW_ONLY_DO_NOT_FLASH.c"),
        "report": d / ("Beta147_" + which + "_Link_Review.json"),
        "binary": d / "StageBK9_FM808_APP_LINK_ONLY.bin",
        "elf": d / "StageBK9_FM808_REVIEW_ONLY.elf",
    }
    need(not any(p.is_symlink() for p in (BASE, BASE/which, d, *paths.values())),
         "symlink in review path")
    need(all(p.is_file() for p in paths.values()), "missing owner-linked review file")
    return paths


def provenance(which: str, paths):
    c = paths["source"].read_bytes()
    native = paths["binary"].read_bytes()
    info = json.loads(paths["report"].read_text(encoding="utf-8"))
    need(type(info) is dict, "invalid review report")
    need(info.get("variant") == which and info.get("identity") == "FM-1_816",
         "review variant or firmware identity mismatch")
    need(info.get("flash_approved") is False and
         info.get("device_access") is False and
         info.get("physical_writes") is False,
         "not an offline and nonflash review report")
    need(info.get("status") ==
         "B147 JIELI LINK PASS; NOT SAFE TO FLASH; XIP/IRQ AUDIT OPEN",
         "native review does not contain explicit link-pass and no-flash status")
    need(sha(c) == SOURCE_HASH[which] == info.get("source_sha256"),
         "generated C SHA-256 or immutable source directory mismatch")
    need(sha(native) == info.get("native_sha256") and
         len(native) == info.get("linked_native_bytes"),
         "native app hash or bytes differ from linked report")
    need(info.get("free_static_ram", 0) >= 3072 and
         info.get("gap_to_BBD1", 0) >= 4096,
         "review memory reserve gate not met")
    with paths["elf"].open("rb") as f:
        need(f.read(4) == b"\\x7fELF", "linked ELF has invalid signature")
    return info


def symbol_rows(rows, names):
    return {name: [
        {"section": s["section"], "vma": s["vma"], "bytes": s["bytes"]}
        for s in rows if s["symbol"] == name
    ] for name in names}


def windows(disassembly: str, names, limit: int = 85):
    """Get bounded native disassembly excerpts around named function labels."""
    need(10 <= limit <= 250, "invalid disassembly excerpt limit")
    lines = disassembly.splitlines()
    loc = [(i, LABEL.match(line).group(1)) for i, line in enumerate(lines)
           if LABEL.match(line)]
    result = {}
    for name in names:
        matches = [j for j, (_, sym) in enumerate(loc) if sym == name]
        if not matches:
            result[name] = {"found": False, "lines": [], "truncated": False}
            continue
        at, _ = loc[matches[0]]
        end = loc[matches[0]+1][0] if matches[0]+1 < len(loc) else len(lines)
        segment = lines[at:end]
        result[name] = {"found": True, "lines": segment[:limit],
                        "truncated": len(segment) > limit,
                        "total_lines": len(segment)}
    return result


def inspect(which: str, max_lines: int):
    # Import only the existing read-only ELF parsers and JieLi objdump wrapper.
    from beta135_fm816_linked_symbols import parse_sections, parse_symbols
    import build_beta01 as tool

    paths = files_for(which)
    info = provenance(which, paths)
    header = tool.tc("common/bin/objdump", "-h", paths["elf"])
    symbols = tool.tc("common/bin/objdump", "-t", paths["elf"])
    disassembly = tool.tc("common/bin/objdump", "-d", "-j", ".ram_text",
                          paths["elf"])
    sections = parse_sections(header)
    rows = parse_symbols(symbols)
    sel = symbol_rows(rows, (ISR, TICK, *DANGER, *EXTRA))
    need(len(sel[ISR]) == 1 and sel[ISR][0]["section"] == ".ram_text",
         "IRQ symbol absent or not in fast RAM")
    need(len(sel[TICK]) == 1 and sel[TICK][0]["section"] == ".ram_text",
         "scanner symbol absent or not in fast RAM")
    need(not any(sel[name] for name in DANGER),
         "shared helper unexpectedly emitted out of line")
    need(info.get("sections", {}).get(".ram_text") ==
         sections[".ram_text"]["bytes"],
         "RAM section disagrees with native review report")

    return {
        "scope": "read-only native ELF inventory, NOT transitive safety proof",
        "variant": which,
        "native_sha256": info["native_sha256"],
        "native_app_bytes": info["linked_native_bytes"],
        "free_static_ram": info["free_static_ram"],
        "gap_to_BBD1": info["gap_to_BBD1"],
        "sections": {k: v for k, v in sections.items()
                     if k in (".text", ".ram_text", ".data", ".bss")},
        "symbols": sel,
        "ramtext_disassembly_lines": len(disassembly.splitlines()),
        "function_excerpts": windows(disassembly, (ISR, TICK), max_lines),
        "warnings": [
            "Function placement alone does NOT prove NOR/XIP-safe transitive calls or data reads",
            "Inspect full disassembly, IRQ63 vector ownership, fault handler and 10kHz worst case before any firmware candidate",
            "No flash, USB, MIDI, NOR or firmware package was accessed or written",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=tuple(SOURCE_HASH), default="combined")
    parser.add_argument("--max-lines", type=int, default=85,
                        help="Disassembly excerpt lines per function; maximum 250")
    args = parser.parse_args(argv)
    try:
        need(10 <= args.max_lines <= 250, "max-lines outside safe range")
        # This import directory is the original repository's established
        # read-only linker tools; no Git checkout, build or flashing required.
        sys.path[:0] = [str(ROOT / "scripts"),
                        str(ROOT / "hardware/ac791n/tools")]
        print(json.dumps(inspect(args.variant, args.max_lines), indent=2))
        return 0
    except (Stop, OSError, KeyError, ValueError, ImportError) as exc:
        print("STOP:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
