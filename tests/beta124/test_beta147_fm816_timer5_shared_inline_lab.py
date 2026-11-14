"""B147 offline FM816 MPC UI / TIMER5 scanner source guard tests.

Uses actual pinned FM793 ancestor in the repo to reconstruct B138 combined
C from the original, then applies B147 review transforms. No MCU toolchain,
no hardware, no firmware image and no changed musical source files.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta147_fm816_timer5_shared_inline_lab as b
import beta136_fm816_mpc_review as parent
import beta138_fm816_led_lcd_audit as audit


class SourceLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        cls.source=parent.variant_source(original,"combined")

    def test_ui_is_exactly_three_header_color_changes_and_neutral_contrast(self):
        candidate=b.variants(self.source,"ui")
        self.assertIn("#define BB_DIM    0x528Au",candidate)
        self.assertNotIn("#define BB_DIM    0x39E7u",candidate)
        self.assertEqual(b.protected_functions(self.source,candidate,"ui"),12)
        for name in ("bb52_render","bb430_render_seq","bb65_render_seq"):
            original=audit.function_source(self.source,name)
            updated=audit.function_source(candidate,name)
            self.assertEqual(
                updated,original.replace(
                    "bb903_rect(px,sy,0,0,240,5,BB_GREEN);",
                    "bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);",1))
        self.assertIn("bb903_render_wave",candidate)
        self.assertIn("bb903_render_edit",candidate)
        self.assertIn("bb136_map_dirty",candidate)
        self.assertIn("if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",candidate)

    def test_timer_patch_uses_exact_pinned_scanner_once_not_two_gpio_writers(self):
        candidate=b.variants(self.source,"irq")
        self.assertEqual(b.protected_functions(self.source,candidate,"irq"),13)
        self.assertEqual(candidate.count("fm1_input_tick();"),1)
        self.assertEqual(candidate.count("fm1_input_scan(); /* fail-closed boot fallback */"),1)
        # The B147 RAM placement forward-declaration is not a scan call.
        self.assertIn("static void fm1__sr_word(uint32_t) BB147_INLINE_FN;",candidate)
        self.assertEqual(candidate.count("fm1__sr_word("),1)
        self.assertNotIn("fm1__sr_word(0xFFFFu^(1u<<p)",candidate)
        self.assertEqual(candidate.count("bb145_timer5_begin();"),1)
        self.assertEqual(candidate.count("bb145_led_publish();"),1)
        self.assertIn("fm1_timer5_start(bb145_timer5_irq,5u);",candidate)
        self.assertIn("fm1_irq_enable_all();",candidate)
        self.assertIn('static volatile __typeof__(bb145_irq_in) fm1_in;',candidate)
        self.assertIn("static uint8_t fm1_led[FM1_NCOL];",candidate)
        self.assertIn("#define fm1_led_key bb145_stage_led_key",candidate)
        self.assertIn('section(".ram_text"),interrupt("")',candidate)
        # Only reject active directives; the C comment explaining the
        # original unsupported pragma is intentionally retained.
        # Avoid unittest dumping the multi-megabyte generated C on failure.
        self.assertFalse(re.search(r"(?m)^\s*#pragma\s+clang\s+section\b", candidate),
                         "unsupported active Clang section pragma in generated source")
        for fn in ("fm1_input_tick", "fm1__frame", "fm1__keys",
                   "fm1__key", "fm1__sr_word", "fm1__sr_bit",
                   "fm1__sr_latch", "fm1__led_lines", "fm1__rows"):
            self.assertIn(fn+"(",candidate)
        self.assertIn("static void fm1_input_tick(void) BB147_FAST_FN;",candidate)
        self.assertIn(
            '#define BB147_FAST_FN __attribute__((section(".ram_text"),noinline,used))',
            candidate)
        self.assertEqual(candidate.count("BB147_INLINE_FN;"),8)
        self.assertEqual(candidate.count("BB147_FAST_FN;"),1)
        self.assertIn("#define BB147_INLINE_FN __attribute__((always_inline))",
                      candidate)
        self.assertNotIn('static void fm1__led_lines(uint32_t) BB147_FAST_FN;',
                         candidate)
        self.assertIn("static void fm1__sr_latch(void) BB147_INLINE_FN;",candidate)
        for table in ("FM1_KEYMAP[6][11]", "FM1_ENC[7][4]",
                      "FM1_LED_PORT[6]", "FM1_LED_BIT[6]"):
            self.assertIn(table+" BB147_RAM_TABLE;",candidate)
        self.assertIn('fm1_in.pressed|=bb145_irq_in.pressed;',candidate)
        self.assertIn('fm1_in.released|=bb145_irq_in.released;',candidate)
        self.assertIn('fm1_in.enc_steps[e]=(int16_t)v;',candidate)
        self.assertIn("bb145_irq_in.enc_steps[e]=0;",candidate)
        self.assertIn("for(i=0u;i<FM1_NCOL;i++)bb145_irq_led[i]=fm1_led[i];",
                      candidate)
        self.assertIn("(bb145_irq_in.buttons & (1u<<FM1_BTN_OCT_DOWN))",
                      candidate)
        self.assertNotIn("(fm1_in.buttons & (1u<<FM1_BTN_OCT_DOWN))",
                         audit.function_source(candidate,"boot_recovery_requested"))
        self.assertEqual(candidate.count("bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();"),1)

    def test_combined_preserves_audio_and_waveform_while_retargeting_led_input(self):
        combined=b.variants(self.source,"combined")
        self.assertEqual(b.protected_functions(self.source,combined,"combined"),10)
        for f in (
            "bb_audio_service","bb903_render_wave","bb903_render_edit",
            "bb430_home_controls","bb903_lcd_ready","bb903_render_strip",
            "bb430_set_leds","bb430_render_mixer","bb430_render_synth",
            "bb430_render_drum"):
            self.assertEqual(audit.function_source(self.source,f),
                             audit.function_source(combined,f),f)
        self.assertIn("static uint16_t bb903_strip[2][240u * BB903_STRIP_H]",combined)
        self.assertIn("#define BB903_STRIP_H 16u",combined)
        self.assertIn("#define BB903_STRIPS 15u",combined)
        self.assertEqual(combined.count("b126_usb_service()"),
                         self.source.count("b126_usb_service()"))
        self.assertEqual(combined.count("b124_drum_boot_mount()"),
                         self.source.count("b124_drum_boot_mount()"))

    def test_fails_closed_on_original_input_scan_or_ui_anchor_drift(self):
        altered=self.source.replace(
            "fm1__sr_word(0xFFFFu^(1u<<p)",
            "fm1__sr_word(0x0000u^(1u<<p)",1)
        # An unrecognised 74HC595 scan must never be blindly patched.
        with self.assertRaises(parent.Stop):
            b.source_with_irq(altered.replace(
                "fm1__sr_word(","other_column_drive(",1))
        with self.assertRaises(parent.Stop):
            b.source_with_irq(
                self.source.replace(
                    "    bb_audio_init();\n    normal_loop();",
                    "    bb_audio_init();\n    boot_alternative();",1))
        with self.assertRaises(parent.Stop):
            b.source_with_ui(
                self.source.replace(
                    "bb903_rect(px,sy,0,0,240,5,BB_GREEN);",
                    "bb903_rect(px,sy,0,0,240,5,BB_RED);",1))
        with self.assertRaises(parent.Stop):
            b.variants(self.source,"wrong")

    def test_rejects_second_foreground_column_drive_after_placing_ram_prototype(self):
        # A RAM forward-declaration is permitted; an extra actual
        # foreground shift-register call must still fail closed.
        before="    bb_audio_init();\n    normal_loop();"
        self.assertEqual(self.source.count(before),1)
        altered=self.source.replace(
            before,
            "    fm1__sr_word(0x1234u); /* unintended second GPIO writer */\n"+before,
            1)
        with self.assertRaises(parent.Stop):
            b.source_with_irq(altered)

    def test_review_output_is_source_addressed_and_preserves_old_evidence(self):
        original=b.variants(self.source,"irq")
        updated=original.replace("noinline,used", "noinline,used,optnone", 1)
        self.assertNotEqual(original,updated)
        first=b.review_output_dir("irq",original)
        repeated=b.review_output_dir("irq",original)
        revised=b.review_output_dir("irq",updated)
        self.assertEqual(first,repeated)
        self.assertNotEqual(first,revised)
        self.assertEqual(first.parent,b.DEST/"irq")
        self.assertEqual(revised.parent,b.DEST/"irq")
        self.assertEqual(first.name,"source-"+parent.sha(original.encode("utf-8")))
        self.assertEqual(revised.name,"source-"+parent.sha(updated.encode("utf-8")))
        self.assertNotEqual(first,b.DEST/"irq")
        self.assertTrue(first.name.startswith("source-"))
        with self.assertRaises(parent.Stop):
            b.review_output_dir("../unsafe",original)

    def test_all_variants_remain_source_only_and_writes_refused(self):
        path=ROOT/"scripts/beta147_fm816_timer5_shared_inline_lab.py"
        code=path.read_text()
        # Keep assertion output small even when the generated source grows.
        # Testing source guards must not print the whole source on failure.
        forbidden=("mido.open_output(", "usb_write(", "ota_fwrite(",
                   "nor_erase(", "fwsc_pack(", "M-UPGRADE(",
                   "#pragma clang section text=")
        for marker in forbidden:
            self.assertFalse(marker in code,
                             "disallowed writer/compiler directive: "+marker)
        required=("original.previous.stage_fm812_validator(",
                  "gap>=4096", "free>=3072",
                  'strip[0]["bytes"]==15360', "EXPECTED_B138_NATIVE=",
                  "required TIMER5 scanner must be one emitted symbol;",
                  "TIMER5 scanner in wrong ELF section:",
                  "B147_FAST_FN", "fm1__sr_latch",
                  "shared input helper not fully inlined:",
                  'tick[0]["section"]==".ram_text"',
                  "fm1_input_scan(); /* fail-closed boot fallback */",
                  "def review_output_dir(which, candidate):",
                  'return DEST/which/("source-"+digest)',
                  "out=review_output_dir(which,candidate)")
        for marker in required:
            self.assertTrue(marker in code,
                            "missing B147 link/safety gate: "+marker)

if __name__=="__main__":
    unittest.main()
