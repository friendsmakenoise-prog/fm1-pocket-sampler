"""B158 regression: Mixer/Drum FX origin, sequencer FX=QUANTIZE indicator.

Synthetic fixture reconstructs the repository's FM793 chain but never
claims that source equals the actual owner-linked B155 firmware. The
production path separately requires the exact owner FM819 C SHA.
All tests are offline and cannot write firmware or device data.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta158_fm820_fx_context_seq_glow_review as b
import beta155_fm819_fx_return_glow_review as b155
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as mpc
import beta138_fm816_led_lcd_audit as audit


class FXContextRepair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        combined=mpc.variant_source(original,"combined")
        b147src=b147.variants(combined,"combined")
        b152src=b152.candidate_source(b147src)
        cls.previous=b155.candidate_source(b152src)
        cls.current=b.candidate_source(cls.previous)

    def test_owner_fm819_source_and_native_fingerprints_remain_unchanged(self):
        self.assertEqual(b.PARENT_SHA,
          "657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8")
        self.assertEqual(b.PARENT_NATIVE_SHA,
          "5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7")
        self.assertEqual(b.PARENT_NATIVE_BYTES,346000)
        self.assertEqual(b.PARENT_FREE_RAM,10896)
        self.assertEqual(b.PARENT_BBD1_GAP,5968)
        self.assertEqual(b.TARGET_IDENTITY,"FM-1_820")
        self.assertNotEqual(mpc.sha(self.previous.encode()),b.PARENT_SHA)

    def test_real_native_parent_SHA_is_fail_closed(self):
        fixture=mpc.sha(self.previous.encode())
        with (patch.object(b.b155,"parent_source",return_value=self.previous),
              patch.object(b.b155,"candidate_source",side_effect=lambda x:x),
              patch.object(b,"PARENT_SHA",fixture)):
            self.assertEqual(b.parent_source(),self.previous)
        with (patch.object(b.b155,"parent_source",return_value=self.previous),
              patch.object(b.b155,"candidate_source",side_effect=lambda x:x)):
            with self.assertRaisesRegex(mpc.Stop,"owner-flashed B155 source SHA changed"):
                b.parent_source()

    def test_return_page_assignment_only_restores_true_origination(self):
        original=audit.function_source(self.previous,"bb74_fx_press")
        fixed=audit.function_source(self.current,"bb74_fx_press")
        self.assertIn("bb430_page==BB430_PAGE_MIXER ?",original)
        self.assertIn("BB430_PAGE_DRUM : bb430_page);",original)
        self.assertNotIn("BB430_PAGE_DRUM : bb430_page);",fixed)
        self.assertIn("bb74_fx_return_page=bb430_page;",fixed)
        self.assertEqual(fixed.count("bb74_fx_return_page=bb430_page;"),1)
        self.assertNotIn("bb74_fx_return_page=BB430_PAGE_DRUM",fixed)

    def test_mixer_delay_crush_returns_to_mixer_not_drums(self):
        s=audit.function_source(self.current,"bb74_fx_press")
        self.assertIn("bb74_fx_active=1u;",s)
        self.assertIn("bb74_fx_return_page=bb430_page;",s)
        self.assertIn("bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_DELAY;",s)
        self.assertIn("else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;",s)
        self.assertIn("bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;",s)
        self.assertNotIn("bb430_page=BB430_PAGE_HOME",s)

    def test_drum_delay_crush_returns_to_drums_and_synth_to_synth(self):
        s=audit.function_source(self.current,"bb74_fx_press")
        self.assertIn("bb74_fx_return_page=bb430_page;",s)
        self.assertIn("bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;",s)
        self.assertNotIn("BB430_PAGE_DRUM : bb430_page",s)
        self.assertIn("bb74_return_env=bb690_open;bb74_return_lfo=bb686_page;",s)
        self.assertIn("bb74_return_edit=bb691_open;",s)
        self.assertIn("bb690_open=bb74_return_env;bb686_page=bb74_return_lfo;",s)
        self.assertIn("bb691_open=bb74_return_edit;",s)
        self.assertIn("bb430_silence_input_edges(notes);bb53_mixer_prev=notes;",s)

    def test_sequencer_fx_is_quantize_not_navigation(self):
        for marker in (
            'if (p&(1u<<BB430_BTN_FX)) { bb440_quantize_current(); return; }',
            'if(p&(1u<<BB430_BTN_FX)){bb66_quantise();return;}',
            'if (bb440_tools_open) return;',
            'if(bb66_tools_open)return;',
        ):
            self.assertIn(marker,self.current)
            self.assertIn(marker,self.previous)
        for fn in ("bb430_render_seq","bb65_render_seq","bb52_render","bb53_mixer_keys"):
            self.assertEqual(audit.function_source(self.current,fn),
                             audit.function_source(self.previous,fn))

    def test_fx_dim_remains_on_when_main_seq_is_usable(self):
        leds=audit.function_source(self.current,"bb430_set_leds")
        self.assertIn("case BB430_PAGE_SEQ:",leds)
        self.assertIn("case BB65_PAGE_BASS_SEQ:",leds)
        self.assertIn("(1u<<BB430_BTN_FX)",leds)
        self.assertIn("if((bb430_page==BB430_PAGE_SEQ &&",leds)
        self.assertIn("(bb440_tools_open || bb440_recording_active || bb440_countin_active)) ||",leds)
        self.assertIn("(bb430_page==BB65_PAGE_BASS_SEQ &&",leds)
        self.assertIn("(bb66_tools_open || bb66_recording || bb440_countin_active)))",leds)
        self.assertIn("avail&=~(1u<<BB430_BTN_FX);",leds)
        self.assertLess(leds.index("avail&=~(1u<<BB430_BTN_FX);"),
                        leds.index("for(k=0u;k<14u;k++)if(avail&(1u<<k))"))
        self.assertEqual(leds.count("avail&=~(1u<<BB430_BTN_FX);"),1)

    def test_fx_quantize_must_not_be_glowing_during_active_recording_or_countin(self):
        original=self.previous
        current=self.current
        for marker in (
          "if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;",
          "if(bb66_recording || bb440_countin_active || !per)return;",
        ):
            self.assertIn(marker,original)
            self.assertIn(marker,current)
        led=audit.function_source(current,"bb430_set_leds")
        self.assertIn("bb440_recording_active || bb440_countin_active",led)
        self.assertIn("bb66_recording || bb440_countin_active",led)

    def test_nonseq_fx_glow_and_quick_fx_bright_remain(self):
        leds=audit.function_source(self.current,"bb430_set_leds")
        self.assertIn("fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_MIXER",leds)
        self.assertIn("bb152_stage_led_dim_key(BB430_BTN_FX,1u);",leds)
        self.assertIn("if(bb430_page!=BB430_PAGE_HOME &&",leds)
        self.assertIn("bb430_page!=BB430_PAGE_SEQ &&",leds)
        self.assertIn("bb430_page!=BB65_PAGE_BASS_SEQ)",leds)
        self.assertEqual(leds.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);"),1)

    def test_tools_page_disables_only_fx_glow_not_any_other_buttons(self):
        prior=audit.function_source(self.previous,"bb430_set_leds")
        new=audit.function_source(self.current,"bb430_set_leds")
        self.assertEqual(new,
            prior.replace(
                "        for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);",
                "        /* FX=APPLY QUANTIZE on SEQ, not an Effects shortcut.\n"
                "         * Quantize is unavailable during Tools, recording or count-in:\n"
                "         * mirror both lane handlers' early-return conditions exactly. */\n"
                "        if((bb430_page==BB430_PAGE_SEQ &&\n"
                "            (bb440_tools_open || bb440_recording_active || bb440_countin_active)) ||\n"
                "           (bb430_page==BB65_PAGE_BASS_SEQ &&\n"
                "            (bb66_tools_open || bb66_recording || bb440_countin_active)))\n"
                "            avail&=~(1u<<BB430_BTN_FX);\n"
                "        for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);",
            1))
        self.assertEqual(prior.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);"),
                         new.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);"))

    def test_only_two_actual_C_functions_change(self):
        for name in audit.PROTECTED:
            if name=="bb430_set_leds":continue
            self.assertEqual(audit.function_source(self.previous,name),
                             audit.function_source(self.current,name),name)
        for fn in ("bb74_fx_press","bb430_set_leds"):
            self.assertNotEqual(audit.function_source(self.previous,fn),
                                audit.function_source(self.current,fn),fn)
        for marker in ("b126_usb_service()","b124_drum_boot_mount()",
                       "bb145_timer5_begin();","bb145_led_publish();",
                       "fm1_input_tick();","bb152_irq_dim[i]=fm1_led_dim[i];"):
            self.assertEqual(self.previous.count(marker),self.current.count(marker))

    def test_6us_glow_timing_and_fast_led_scanner_unchanged(self):
        for marker in ("#define FM1_GLOW_NS 6000u","#undef FM1_GLOW_NS",
                       "#define fm1_ticks() FM1_T4_CNT",
                       "#undef fm1_ticks","fm1_input_tick();"):
            self.assertEqual(self.current.count(marker),self.previous.count(marker))
        self.assertEqual(self.current.count("#include \"fm1_input.h\""),1)
        self.assertNotIn("#define FM1_GLOW_NS 4000u",self.current)
        self.assertIn("bb152_irq_dim[i]=fm1_led_dim[i];",self.current)

    def test_fail_closed_when_source_is_changed_unexpectedly(self):
        bad=self.previous.replace("BB430_PAGE_DRUM : bb430_page);",
                                  "BB430_PAGE_HOME : bb430_page);",1)
        with self.assertRaisesRegex(mpc.Stop,"forced DRUM return"):
            b.fix_quick_fx_return(bad)
        bad=self.previous.replace(
            "for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);",
            "for(k=0u;k<14u;k++)if(avail&(1u<<k))fm1_led_key(k,1u);",1)
        with self.assertRaisesRegex(mpc.Stop,"availability mask publication"):
            b.sync_sequencer_fx_glow(bad)

    def test_source_review_is_content_addressed_offline_without_fwsc(self):
        out=b.output_folder(self.current)
        self.assertEqual(out.parent,b.DEST)
        self.assertEqual(len(out.name.removeprefix("source-")),64)
        program=(ROOT/"scripts/beta158_fm820_fx_context_seq_glow_review.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "ota_fwrite(","fl_erase(","usb_write(",
                          "M-UPGRADE(","send_firmware("):
            self.assertNotIn(forbidden,program)
        self.assertIn('"flash_approved":False',program)
        self.assertIn('"physical_writes":False',program)
        self.assertIn('"future_trial_identity":TARGET_IDENTITY',program)


if __name__=="__main__":
    unittest.main()
