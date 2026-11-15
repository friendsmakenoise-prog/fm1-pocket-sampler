"""B155 user-requested FX loop and slightly brighter stable glow regressions.

Use exact old FM793 reference only as a synthetic source fixture; the
production builder independently SHA-pins the actual linked B152 source.
No hardware, MIDI, NOR, FWSC or native toolchain during these tests.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta155_fm819_fx_return_glow_review as b
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as mpc
import beta138_fm816_led_lcd_audit as audit


class FM819Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        historical=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        cls.base=mpc.variant_source(historical,"combined")
        cls.b147=b147.variants(cls.base,"combined")
        cls.parent=b152.candidate_source(cls.b147)
        cls.new=b.candidate_source(cls.parent)

    def test_full_fm818_production_provenance_kept_pinned(self):
        self.assertEqual(b.B152_SOURCE_SHA,
          "907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080")
        self.assertEqual(b.B152_NATIVE_SHA,
          "d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097")
        self.assertEqual(b.B152_NATIVE_BYTES,345920)
        self.assertEqual(b.B152_FREE_RAM,10896)
        self.assertEqual(b.B152_BANK_GAP,6048)
        self.assertEqual(b.IDENTITY,"FM-1_819")
        self.assertNotEqual(mpc.sha(self.parent.encode()),b.B152_SOURCE_SHA)

    def test_actual_fm818_source_sha_is_required_before_native_patch(self):
        fake=mpc.sha(self.parent.encode())
        with (patch.object(b.b152,"parent_source",return_value=self.b147),
              patch.object(b,"B152_SOURCE_SHA",fake)):
            self.assertEqual(b.parent_source(),self.parent)
        with patch.object(b.b152,"parent_source",return_value=self.b147):
            with self.assertRaisesRegex(mpc.Stop,"actual successful B152 source differs"):
                b.parent_source()

    def test_4us_to_6us_glow_only_inside_single_hal_include(self):
        old=self.parent
        new=self.new
        self.assertNotIn("FM1_GLOW_NS",old)
        self.assertEqual(new.count("#define FM1_GLOW_NS 6000u"),1)
        self.assertEqual(new.count("#undef FM1_GLOW_NS"),1)
        self.assertLess(new.index('#include "fm1_time.h"'),
                        new.index("#define FM1_GLOW_NS 6000u"))
        self.assertLess(new.index("#define FM1_GLOW_NS 6000u"),
                        new.index('#include "fm1_input.h"'))
        self.assertLess(new.index('#include "fm1_input.h"'),
                        new.index("#undef FM1_GLOW_NS"))
        self.assertEqual(b.GLOW_NS_PREVIOUS,4000)
        self.assertEqual(b.GLOW_NS_TRIAL,6000)
        self.assertEqual(new.count("#include \"fm1_input.h\""),1)
        self.assertEqual(new.count("fm1_input_tick();"),1)
        self.assertEqual(new.count("bb145_timer5_begin();"),1)
        self.assertEqual(new.count("bb145_led_publish();"),1)
        self.assertEqual(new.count("#define fm1_ticks() FM1_T4_CNT"),1)
        self.assertEqual(new.count("#undef fm1_ticks"),1)

    def test_glow_edit_is_only_exact_scoped_macro(self):
        expected=self.parent.replace(
            "#define fm1_ticks() FM1_T4_CNT\n",
            "#define fm1_ticks() FM1_T4_CNT\n"
            "/* B155: the owner's 4us FM818 dim pulses are too faint. Keep\n"
            " * exact 10kHz Timer5 scan and TIMER4 counter; only 6us glow. */\n"
            "#define FM1_GLOW_NS 6000u\n",1).replace(
            "#undef fm1_ticks\nstatic volatile __typeof__(bb145_irq_in) fm1_in;",
            "#undef fm1_ticks\n#undef FM1_GLOW_NS\n"
            "static volatile __typeof__(bb145_irq_in) fm1_in;",1)
        self.assertEqual(b.adjust_glow(self.parent),expected)

    def test_mixer_fx_cycle_restores_drums_not_home(self):
        original=audit.function_source(self.parent,"bb74_fx_press")
        updated=audit.function_source(self.new,"bb74_fx_press")
        self.assertIn("bb74_fx_active=1u;bb74_fx_return_page=bb430_page;",original)
        self.assertIn("bb430_page==BB430_PAGE_MIXER ?",updated)
        self.assertIn("BB430_PAGE_DRUM : bb430_page);",updated)
        self.assertIn("bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_DELAY;",updated)
        self.assertIn("else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;",updated)
        self.assertIn("bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;",updated)
        self.assertNotIn("bb430_page=BB430_PAGE_HOME;",updated)
        self.assertIn("bb690_open=bb74_return_env;bb686_page=bb74_return_lfo;",updated)
        self.assertIn("bb430_silence_input_edges(notes);bb53_mixer_prev=notes;",updated)

    def test_fx_from_non_mixer_remains_on_original_source_page(self):
        s=audit.function_source(self.new,"bb74_fx_press")
        self.assertEqual(s.count("BB430_PAGE_DRUM : bb430_page"),1)
        self.assertNotIn("bb74_fx_return_page=BB430_PAGE_DRUM;",s)
        self.assertIn("bb74_fx_active=0u;",s)
        self.assertIn("bb430_page=bb74_fx_return_page;",s)
        self.assertEqual(
            audit.function_source(self.parent,"bb53_mixer_keys"),
            audit.function_source(self.new,"bb53_mixer_keys"))

    def test_fx_button_dim_maps_actual_global_handler_contexts(self):
        s=audit.function_source(self.new,"bb430_set_leds")
        self.assertIn("if(bb430_page!=BB430_PAGE_HOME &&",s)
        self.assertIn("bb430_page!=BB430_PAGE_SEQ &&",s)
        self.assertIn("bb430_page!=BB65_PAGE_BASS_SEQ)",s)
        self.assertIn("bb152_stage_led_dim_key(BB430_BTN_FX,1u);",s)
        self.assertEqual(s.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);"),1)
        self.assertIn("fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_MIXER",s)
        # Full masks win over dim: active FX quick strip is bright.
        self.assertIn("bb152_irq_dim[i]=fm1_led_dim[i];",self.new)
        self.assertIn("for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);",s)

    def test_seq_fx_quantise_and_bass_seq_fx_unchanged(self):
        for name in ("bb430_render_seq","bb65_render_seq","bb52_render"):
            self.assertEqual(audit.function_source(self.parent,name),
                             audit.function_source(self.new,name),
                             "sequencer visual/audio change: "+name)
        a=audit.function_source(self.parent,"bb430_set_leds")
        c=audit.function_source(self.new,"bb430_set_leds")
        for marker in (
            "case BB430_PAGE_SEQ:",
            "case BB65_PAGE_BASS_SEQ:",
            "avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC)|",
            "(1u<<BB430_BTN_FX)",
        ):
            self.assertIn(marker,a)
            self.assertIn(marker,c)

    def test_all_protected_audio_lcd_nor_usb_and_project_functions_unchanged(self):
        for name in audit.PROTECTED:
            if name=="bb430_set_leds":continue
            with self.subTest(name=name):
                self.assertEqual(audit.function_source(self.parent,name),
                                 audit.function_source(self.new,name))
        for callsite in ("b126_usb_service()","b124_drum_boot_mount()",
                         "fm1_input_tick();","bb145_led_publish();"):
            self.assertEqual(self.parent.count(callsite),self.new.count(callsite))

    def test_wrong_led_or_fx_anchor_fails_closed(self):
        bad=self.parent.replace("bb74_fx_active=1u;bb74_fx_return_page=bb430_page;",
                                "bb74_fx_active=1u;bb74_fx_return_page=1u;",1)
        with self.assertRaisesRegex(mpc.Stop,"original FX quick-cycle"):
            b.correct_fx_cycle(bad)
        bad=self.parent.replace("#define fm1_ticks() FM1_T4_CNT",
                                "#define fm1_ticks() untrusted_timer4()",1)
        with self.assertRaisesRegex(mpc.Stop,"native per-frame dim pulse"):
            b.adjust_glow(bad)
        bad=self.parent.replace(
            "fm1_led_key(14u+24u+(uint32_t)bb410_active_track,1u);",
            "fm1_led_key(14u+24u+(uint32_t)bb410_active_track,0u);",1)
        with self.assertRaisesRegex(mpc.Stop,"FX button global glow"):
            b.correct_fx_led(bad)

    def test_review_candidate_firmware_is_never_packaged_or_flashes(self):
        p=b.out_dir(self.new)
        self.assertEqual(p.parent,b.DEST)
        self.assertEqual(len(p.name.removeprefix("source-")),64)
        script=(ROOT/"scripts/beta155_fm819_fx_return_glow_review.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "ota_fwrite(","fl_erase(","usb_write(",
                          "M-UPGRADE(","send_firmware("):
            self.assertNotIn(forbidden,script)
        self.assertIn('"flash_approved":False',script)
        self.assertIn('"physical_writes":False',script)
        self.assertIn('"target_trial_identity":IDENTITY',script)

    def test_source_and_native_link_budgets_fail_closed(self):
        script=(ROOT/"scripts/beta155_fm819_fx_return_glow_review.py").read_text()
        for gate in ("gap>=4096","free>=3072",
                     'section"]==".ram_text"',
                     'bb152_irq_dim',
                     "strip[0][\"bytes\"]==15360",
                     'native.count(b"FM-1_994")==2',
                     'origin.previous.BRIDGE_MARK',
                     'DX7_Bass_validator_sha256'):
            self.assertIn(gate,script)


if __name__=="__main__":
    unittest.main()
