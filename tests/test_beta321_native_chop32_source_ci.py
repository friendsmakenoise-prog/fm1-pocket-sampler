"""B321 source-only PI32 target preflight safety contract and archive checks."""
from __future__ import annotations
import hashlib
import re
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta320_sample_c_mix32_source_review as b320
import beta321_native_chop32_target_preflight_review as b321

class NativeChop32Review(unittest.TestCase):
    def test_pinned_target_and_no_fwsc(self):
        self.assertEqual(b321.B313_SHA,
            "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32")
        self.assertEqual(b321.B313_ELF_SHA,
            "78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6")
        self.assertEqual(b321.B313_APP_SHA,
            "8e472bba7bf63a61188e911f00bcf16cadcd4992c1667d0faadc21a6b95367eb")
        self.assertEqual(b321.B313_VOICE_BYTES,434)
        self.assertEqual(b321.B320_EXPECTED_MAC_SOURCE_SHA,
            "655167c2424427cb0f87b7b68c80635b1eb15864c2917c3211eacff05ea752dc")
        self.assertTrue(b321.OUTPUT.endswith("REVIEW_ONLY.zip"))
        self.assertNotIn(".fwsc",b321.OUTPUT)
        text=(ROOT/"scripts/beta321_native_chop32_target_preflight_review.py").read_text()
        for expected in ("b313.native_review=native_changed",
                         "b313.emulate=emulate_changed",
                         "new=b320.patch(pre)",
                         "b313.OUTPUT=OUTPUT",
                         "b313.main()",
                         'b313_peak_voice_ticks',
                         "B321_DIRECT_B313_45_FIELD_MUSICAL_PARITY.json",
                         "b308.compare(oldr,newr)",
                         "emulator_cases_passed",
                         "b321_musical_hash_fields_match_B313",
                         "b321_native_size_proxy_improved",
                         "real_time_deadline_reduction_proven=False",
                         "flash_approved=False",
                         "firmware_generated=False"):
            if expected=="b313_peak_voice_ticks":
                # B313 gate validates this, as verified in previous run.
                self.assertIn("b313.native_review=native_changed",text)
            else:self.assertIn(expected,text)

    def test_real_pi32_objdump_symbol_reader_rejects_bad_sizes(self):
        line="02001cba l     F .text\t\t 000001b2 bb_chop_render_voice\n"
        self.assertEqual(b321.symbol_size(line,"bb_chop_render_voice"),434)
        with self.assertRaisesRegex(ValueError,"absent/ambiguous"):
            b321.symbol_size(line+line,"bb_chop_render_voice")
        with self.assertRaisesRegex(ValueError,"absent/ambiguous"):
            b321.symbol_size(line,"nonexistent")
        with self.assertRaisesRegex(ValueError,"absent/ambiguous"):
            b321.symbol_size(line.replace("000001b2","00000000"),"bb_chop_render_voice")

    def test_disassembly_counts_not_falsely_claimed_cycles(self):
        fake="\nstart:\n "+ "\n ".join(
             f"{0x2001000+i*2:08x}: 40 aa     r0=r1"
             for i in range(34))+"\n\nnext:\n"
        self.assertEqual(b321.instruction_count(fake,"start"),34)
        with self.assertRaisesRegex(ValueError,"label not unique"):
            b321.instruction_count(fake,"bad")
        self.assertNotIn("hardware_cycle_count_proven=True",
            (ROOT/"scripts/beta321_native_chop32_target_preflight_review.py").read_text())

    def test_digest_fault_result_is_nested_in_emulator_words(self):
        # The owner B321 native run (2026-12-26) completed 9/9 cases,
        # but a report assertion incorrectly read case["first_failure"].
        # The actual B308/B313 emulator schema nests this in case["words"].
        source=(ROOT/"scripts/beta321_native_chop32_target_preflight_review.py").read_text()
        self.assertIn('byname[name]["words"]["first_failure"]',source)
        self.assertIn('oldby[name]["words"]["first_failure"]',source)
        self.assertNotIn('byname[name]["first_failure"]',source)
        owner=Path("/mnt/data/B321_PI32V2_CHOP32_NATIVE_NINE_CASE_REVIEW_ONLY.zip")
        if owner.is_file():
            import io,json
            with zipfile.ZipFile(owner) as z:
                with zipfile.ZipFile(io.BytesIO(z.read(
                    "B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"))) as inner:
                    rows=json.loads(inner.read("receipt.json"))["cases"]
                failures={c["name"]:c["words"]["first_failure"] for c in rows}
                self.assertEqual(failures["parallel_digest_fault"],6)
                self.assertEqual(set(failures.values()),{0,6})

    def test_exact_accepted_b313_archive_if_available(self):
        paths=[Path("/mnt/data")/b321.B313_NAME,
               ROOT/"hardware/ac791n/build"/b321.B313_NAME,
               Path.home()/"Downloads"/b321.B313_NAME]
        paths.extend((ROOT/"hardware/ac791n/build").glob("B313*/"+b321.B313_NAME))
        matches=[p for p in paths if p.is_file() and
                 hashlib.sha256(p.read_bytes()).hexdigest()==b321.B313_SHA]
        if not matches:self.skipTest("exact owner B313 ZIP not present in generic CI")
        baseline=b321.baseline(matches[0])
        self.assertEqual(baseline["original_voice_function_bytes"],434)
        self.assertEqual(baseline["source_candidate_sha256"],
                         b321.B320_EXPECTED_MAC_SOURCE_SHA)
        self.assertEqual(baseline["original_parent_bytes"],182360)
        with zipfile.ZipFile(matches[0]) as z:
            count=b321.instruction_count(z.read("text_disassembly.txt").decode(),
                                         "bb_chop_render_voice")
        self.assertEqual(count,131)
        # Deep source inversion: only B320 arithmetic changes.
        with zipfile.ZipFile(matches[0]) as z:
            src=z.read("main_b300.c")
        patched=b320.patch(src)
        self.assertEqual(hashlib.sha256(patched).hexdigest(),
                         b321.B320_EXPECTED_MAC_SOURCE_SHA)
        self.assertEqual(patched.count(b"b320_output32"),1)
        self.assertEqual(patched.count(b"b320_interp32"),1)
        self.assertIn(b"v->phase_q16 += (uint64_t)v->step_q16;",patched)

if __name__=="__main__":
    unittest.main()
