"""Host-only tests of the fail-closed FM816 ELF size inventory."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import beta135_fm816_linked_symbols as inventory

HEADERS = """Sections:
Idx Name          Size      VMA       LMA       File off  Algn
  0 .text         00040000 02000120 02000120 00000034 2**2
                  CONTENTS, ALLOC, LOAD, READONLY, CODE
  1 .ram_text     00000200 01c00000 02040120 00040034 2**2
  2 .data         00000120 01c08000 02040320 00040234 2**2
  3 .bss          00003000 01c08120 01c08120 00000000 2**2
"""
SYMBOLS = """SYMBOL TABLE:
02000200 l     F .text  00000040 bb77_delay_mix
02000300 g     F .text  00000080 b124_drum_boot_mount
02000300 g     F .text  00000080 b124_alias
01c08000 l     O .data  00000008 bb77_state
01c08120 l     O .bss   00000200 bb77_ring
02000400 l     F .text  00000000 no_size
02000400 g     F *UND*  00000060 unavailable
"""

class FM816LinkedSymbols(unittest.TestCase):
    def test_sections_are_sizes_not_claimed_flash_headroom(self):
        sizes = inventory.parse_sections(HEADERS)
        self.assertEqual(sizes[".text"]["bytes"], 0x40000)
        self.assertEqual(sizes[".ram_text"]["bytes"], 0x200)
        self.assertEqual(sizes[".data"]["bytes"], 0x120)
        self.assertEqual(sizes[".bss"]["bytes"], 0x3000)
        with self.assertRaisesRegex(inventory.Stop, "missing native ELF"):
            inventory.parse_sections(" 0 .text 00000001 02000120 02000120 0 2**0")
        with self.assertRaisesRegex(inventory.Stop, "duplicate"):
            inventory.parse_sections(HEADERS + HEADERS)

    def test_ranking_keeps_aliases_as_clues_not_additive_savings(self):
        ranked = inventory.parse_symbols(SYMBOLS)
        self.assertEqual(len(ranked), 5)
        self.assertEqual(ranked[0]["symbol"], "bb77_ring")
        self.assertEqual(ranked[0]["bytes"], 512)
        self.assertEqual(ranked[1]["bytes"], 128)
        self.assertEqual(ranked[2]["bytes"], 128)
        self.assertFalse(any(s["symbol"] == "no_size" for s in ranked))
        self.assertFalse(any(s["symbol"] == "unavailable" for s in ranked))

    def test_summary_is_descriptive_and_read_only(self):
        report = inventory.summarize(
            HEADERS, SYMBOLS,
            {"native_app_bytes":345424, "ram_remaining":3504,
             "firmware_app_gap_bytes":6544}, 3)
        self.assertEqual(report["named_symbol_count"], 5)
        self.assertEqual(len(report["largest_named_symbols"]), 3)
        self.assertEqual(report["linked_native_app_bytes"], 345424)
        self.assertFalse(report["device_access"])
        self.assertFalse(report["physical_writes"])
        self.assertIn("not reclaimable savings", report["caution"])
        with self.assertRaisesRegex(inventory.Stop, "no positive-size"):
            inventory.summarize(HEADERS, "", {
                "native_app_bytes":345424, "ram_remaining":3504,
                "firmware_app_gap_bytes":6544
            })

    def test_requires_untampered_native_digest_and_nonflash_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "report.json"
            native = root / "linked.bin"
            elf = root / "linked.elf"
            payload = bytes.fromhex("04818000") + b"A" * 100
            native.write_bytes(payload)
            elf.write_bytes(b"\x7fELF" + b"A" * 100)
            obj = {
                "firmware_identity":"FM-1_816",
                "status":"MAC JIELI LINK PASS; WRITER REVIEW ONLY",
                "flash_approved":False, "device_access":False,
                "native_app_bytes":len(payload),
                "native_sha256":hashlib.sha256(payload).hexdigest(),
                "ram_remaining":3504,
                "firmware_app_gap_bytes":6544
            }
            report.write_text(json.dumps(obj))
            self.assertEqual(inventory.verify_provenance(report,native,elf),obj)
            for change in (
                {"firmware_identity":"FM-1_814"},
                {"flash_approved":True},
                {"device_access":True},
                {"native_sha256":"0"*64},
                {"ram_remaining":100},
                {"firmware_app_gap_bytes":1024},
                {"status":"SOURCE ONLY; NOT FLASH APPROVED"}
            ):
                report.write_text(json.dumps(dict(obj,**change)))
                with self.assertRaises(inventory.Stop):
                    inventory.verify_provenance(report,native,elf)
            report.write_text(json.dumps(obj))
            elf.write_bytes(b"NOTELF")
            with self.assertRaisesRegex(inventory.Stop,"not an ELF"):
                inventory.verify_provenance(report,native,elf)

if __name__ == "__main__":
    unittest.main()
