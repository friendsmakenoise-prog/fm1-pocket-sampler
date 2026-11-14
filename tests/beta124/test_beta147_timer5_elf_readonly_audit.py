"""B147 read-only ELF audit parser, provenance and non-writer checks.

No vendor toolchain, device, generated build or existing ELF is required.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import beta147_timer5_elf_readonly_audit as audit


class OfflineAudit(unittest.TestCase):
    def test_symbol_excerpts_are_bounded_and_named(self):
        dis = ("DISASM HEADER\n"
               "01c00000 <bb145_timer5_irq>:\n"
               "  01c00000: nop\n"
               "  01c00002: call 01c00030 <fm1_input_tick>\n"
               "01c00030 <fm1_input_tick>:\n"
               "  01c00030: nop\n"
               "  01c00032: nop\n"
               "  01c00034: nop\n"
               "  01c00036: nop\n"
               "  01c00038: nop\n"
               "  01c0003a: nop\n"
               "  01c0003c: nop\n"
               "  01c0003e: nop\n"
               "  01c00040: nop\n"
               "  01c00042: nop\n"
               "  01c00044: nop\n"
               "  01c00046: nop\n")
        out = audit.windows(dis, ("bb145_timer5_irq", "fm1_input_tick",
                                  "fm1_fault_c"), limit=10)
        self.assertTrue(out["bb145_timer5_irq"]["found"])
        self.assertEqual(out["bb145_timer5_irq"]["total_lines"], 3)
        self.assertTrue(out["fm1_input_tick"]["found"])
        self.assertTrue(out["fm1_input_tick"]["truncated"])
        self.assertEqual(len(out["fm1_input_tick"]["lines"]), 10)
        self.assertFalse(out["fm1_fault_c"]["found"])
        self.assertFalse(out["fm1_fault_c"]["truncated"])

    def test_address_only_pi32v2_instructions_come_from_verified_elf_vmas(self):
        # Some vendor objdump versions omit local C function labels entirely.
        # The RAM ELF symbol table provides exact start VMAs and sizes.
        dis = ("Disassembly of section .ram_text:\\n"
               " 01c00000: 1234    instruction-a\\n"
               " 01c00002: 5678    instruction-b\\n"
               " 01c00004: 9abc    instruction-c\\n"
               " 01c0282c: def0    irq-instruction\\n"
               " 01c0282e: 1111    irq-tail\\n"
               " 01c02840: 2222    next-symbol\\n").replace("\\\\n", "\\n")
        symbols = {
            "fm1_input_tick": [{"vma": "0x01c00000", "bytes": 6,
                                 "section": ".ram_text"}],
            "bb145_timer5_irq": [{"vma": "0x01c0282c", "bytes": 4,
                                   "section": ".ram_text"}],
        }
        got = audit.windows(dis, ("fm1_input_tick", "bb145_timer5_irq"),
                            limit=10, symbols=symbols)
        self.assertTrue(got["fm1_input_tick"]["found"])
        self.assertEqual(got["fm1_input_tick"]["method"],
                         "ELF VMA+size / instruction address")
        self.assertEqual(got["fm1_input_tick"]["total_lines"], 3)
        self.assertEqual(got["bb145_timer5_irq"]["total_lines"], 2)
        self.assertFalse(any("next-symbol" in line
                             for line in got["bb145_timer5_irq"]["lines"]))

    def test_missing_instruction_address_fails_closed(self):
        symbols = {"fm1_input_tick":
                   [{"vma": "0x01c00000", "bytes": 784,
                     "section": ".ram_text"}]}
        out = audit.windows("01c00002: 1234 nope\\n",
                            ("fm1_input_tick",), limit=10,
                            symbols=symbols)
        self.assertFalse(out["fm1_input_tick"]["found"])
        self.assertEqual(out["fm1_input_tick"]["expected_vma"],
                         "0x01c00000")
        with self.assertRaisesRegex(audit.Stop, "unique RAM symbol"):
            audit.windows("01c00000: 1234 found\\n",
                          ("fm1_input_tick",), limit=10,
                          symbols={"fm1_input_tick": [dict(
                              symbols["fm1_input_tick"][0], section=".text")]})

    def test_known_paths_are_content_addressed(self):
        for variant, digest in audit.SOURCE_HASH.items():
            self.assertEqual(len(digest), 64)
            self.assertTrue(all(c in "0123456789abcdef" for c in digest))
            d = audit.BASE / variant / ("source-" + digest)
            self.assertEqual(d.name, "source-" + digest)
        with self.assertRaises(audit.Stop):
            audit.files_for("../unapproved")

    def test_symbol_rows_preserve_section_and_vma(self):
        entries = [
            {"symbol": "fm1_input_tick", "section": ".ram_text",
             "vma": "0x01c00012", "bytes": 140},
            {"symbol": "fm1_fault_c", "section": ".text",
             "vma": "0x02050112", "bytes": 30},
        ]
        rows = audit.symbol_rows(entries, ("fm1_input_tick", "fm1_fault",
                                           "fm1_fault_c"))
        self.assertEqual(rows["fm1_input_tick"][0]["bytes"], 140)
        self.assertEqual(rows["fm1_fault"], [])
        self.assertEqual(rows["fm1_fault_c"][0]["section"], ".text")

    def test_provenance_rejects_mismatched_source_and_false_flash_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {
                "source": root / "C.c",
                "report": root / "Review.json",
                "binary": root / "Native.bin",
                "elf": root / "App.elf",
            }
            paths["source"].write_bytes(b"not actual linked B147 source")
            paths["binary"].write_bytes(b"fake")
            paths["elf"].write_bytes(b"\x7fELF")
            # Reject mismatched digest even if a JSON record pretends to pass.
            import json
            info = {
                "variant": "irq", "identity": "FM-1_816",
                "flash_approved": False, "device_access": False,
                "physical_writes": False,
                "status": "B147 JIELI LINK PASS; NOT SAFE TO FLASH; XIP/IRQ AUDIT OPEN",
                "source_sha256": hashlib.sha256(b"not actual linked B147 source").hexdigest(),
                "native_sha256": hashlib.sha256(b"fake").hexdigest(),
                "linked_native_bytes": 4, "free_static_ram": 10928,
                "gap_to_BBD1": 6120,
            }
            paths["report"].write_text(json.dumps(info))
            with self.assertRaisesRegex(audit.Stop, "source"):
                audit.provenance("irq", paths)
            info["flash_approved"] = True
            paths["report"].write_text(json.dumps(info))
            with self.assertRaisesRegex(audit.Stop, "offline"):
                audit.provenance("irq", paths)

    def test_audit_never_builds_packages_or_writes_files(self):
        code = (ROOT / "scripts/beta147_timer5_elf_readonly_audit.py").read_text()
        forbidden = (".write_text(", ".write_bytes(", ".mkdir(", ".unlink(",
                     "shutil.rmtree(", "mido.", "usb_write(", "nor_erase(",
                     "ota_fwrite(", "objcopy", "fwsc_pack(", "actual_link(")
        for marker in forbidden:
            self.assertFalse(marker in code, "unsafe audit action: " + marker)
        self.assertTrue('"-d", "-j", ".ram_text"' in code,
                        "expected bounded RAM disassembly source missing")
        self.assertTrue('sha(native) == info.get("native_sha256")' in code,
                        "native binary provenance missing")
        self.assertIn("cannot identify native instructions at RAM ELF symbol VMAs",
                      code)
        self.assertIn("INSN_ADDR = re.compile", code)
        self.assertIn("windows(disassembly, (ISR, TICK), max_lines, sel)",
                      code)


if __name__ == "__main__":
    unittest.main()
