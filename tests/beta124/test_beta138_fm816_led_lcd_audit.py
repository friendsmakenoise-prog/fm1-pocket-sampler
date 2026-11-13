"""B138 offline LED/LCD scheduler, source-preservation and footer ACK tests."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as builder


def synthetic_source():
    # Use actual names of every protected symbol; only bodies in scope matter.
    return "\n".join(
        "static void "+name+"(void)\n{\n"
        '  if (x) { char *q="{ not a brace }"; (void)q; }\n'
        "  /* fake { comment } */\n"
        "}\n"
        for name in audit.PROTECTED
    ) + "\n" + (
        "static void call_services(void) {"
        " b126_usb_service(); b124_drum_boot_mount(); }\n"
        "#define BB903_STRIP_H 24u\n"
    )


class LedLcdAudit(unittest.TestCase):
    def test_source_function_parser_handles_nested_braces_and_literals(self):
        source=synthetic_source()
        for name in audit.PROTECTED:
            extracted=audit.function_source(source,name)
            self.assertTrue(extracted.startswith("static void "+name))
            self.assertIn('"{ not a brace }"',extracted)
            self.assertIn("/* fake { comment } */",extracted)
        with self.assertRaises(builder.Stop):
            audit.function_source(source,"nonexistent")
        with self.assertRaises(builder.Stop):
            audit.function_source(source+"static void normal_loop(void) {}",
                                  "normal_loop")

    def test_can_detect_any_changed_scan_or_audio_or_wave_body(self):
        src=synthetic_source()
        self.assertEqual(audit.verify_protected(src,src,"theme"),
                         len(audit.PROTECTED))
        for name in ("bb64_input_scan","bb430_set_leds","normal_loop",
                     "bb_audio_service","bb903_render_wave",
                     "bb430_render_seq","bb52_render"):
            changed=src.replace("static void "+name+"(void)\n{\n",
                               "static void "+name+"(void)\n{\n  flag=1;\n")
            with self.subTest(name=name),self.assertRaisesRegex(
                    builder.Stop,"modified protected functions"):
                audit.verify_protected(src,changed,"theme")
        with self.assertRaisesRegex(builder.Stop,"USB"):
            audit.verify_protected(src,
                    src.replace("b126_usb_service();",""),"theme")
        with self.assertRaisesRegex(builder.Stop,"drum bank mount"):
            audit.verify_protected(src,
                    src.replace("b124_drum_boot_mount();",""),"theme")

    def test_strips_require_16_row_last_footer_ack(self):
        src=synthetic_source()
        physical=src.replace("#define BB903_STRIP_H 24u",
                "#define BB903_STRIP_H 16u\n"
                "#define BB903_STRIPS 15u\n"
                "bb136_map_dirty(mask);\n"
                "BB136_WAVE_PHYSICAL_MASK\n"
                "BB136_STATUS_PHYSICAL_MASK\n"
                "if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){\n")
        self.assertEqual(audit.verify_protected(src,physical,"strip"),
                         len(audit.PROTECTED))
        with self.assertRaisesRegex(builder.Stop,"missing safe LCD remap"):
            audit.verify_protected(src,physical.replace(
                "if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",
                "if(sy==9u*BB903_STRIP_H){"),"strip")

    def test_adaptive_duty_model_is_clipped_not_timer_based(self):
        self.assertEqual(audit.led_dwell_us(200),32)
        self.assertEqual(audit.led_dwell_us(850),40)
        self.assertEqual(audit.led_dwell_us(5000),72)
        self.assertEqual(audit.led_dwell_us(10000),72)
        scenarios=audit.led_model()
        self.assertGreater(scenarios[0]["modelled_duty_percent"],
                           scenarios[-1]["modelled_duty_percent"])
        self.assertEqual(scenarios[-1]["modelled_duty_percent"],0.72)
        with self.assertRaises(ValueError):
            audit.led_dwell_us(-1)

    def test_no_led_pwm_or_firmware_writer_added(self):
        text=(ROOT/"scripts/beta138_fm816_led_lcd_audit.py").read_text()
        self.assertIn("builder.validated_baseline()",text)
        self.assertIn("builder.variant_source(baseline, which)",text)
        self.assertNotIn("mido.open_output(",text)
        self.assertNotIn("lcd_blit(",text)
        self.assertNotIn("stagebk9_factory_free",text)
        self.assertNotIn(".fwsc",text)

if __name__=="__main__":
    unittest.main()
