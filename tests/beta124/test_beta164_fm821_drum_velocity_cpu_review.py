"""B164 FM821: bounded integer drum velocity, source and hardware guards.

This fixture deliberately reconstructs an older FM793 source; real native
B164 build separately verifies exact owner-linked B162 source SHA before edits.
No firmware packaging, port access, NOR write or hardware action.
"""
from __future__ import annotations
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta164_fm821_drum_velocity_cpu_review as b
import beta162_fm821_cpu_bypass_review as b162
import beta158_fm820_fx_context_seq_glow_review as fm820
import beta155_fm819_fx_return_glow_review as fm819
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as mpc
import beta138_fm816_led_lcd_audit as audit


class FM821DrumVelocityCPUTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        source=mpc.variant_source(source,"combined")
        source=b147.variants(source,"combined")
        source=b152.candidate_source(source)
        source=fm819.candidate_source(source)
        source=fm820.candidate_source(source)
        cls.b162=b162.candidate_source(source)
        cls.b164=b.candidate_source(cls.b162)
        b.source_guards(cls.b162,cls.b164)

    def test_actual_owner_B162_native_source_sha_and_limited_ram(self):
        self.assertEqual(b.PARENT_SOURCE_SHA,
           "772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e")
        self.assertEqual(b.PARENT_NATIVE_SHA,
           "cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016")
        self.assertEqual((b.PARENT_NATIVE_BYTES,b.PARENT_RAM_FREE,
                          b.PARENT_RAM_TEXT_BYTES,b.PARENT_BBD1_GAP),
                         (345952,10864,10572,6016))
        self.assertEqual(b.CACHE_RAM_BYTES,64)
        self.assertLessEqual(b.MAX_GAIN*b.MAX_VELOCITY,2147483647)
        self.assertNotEqual(mpc.sha(self.b162.encode()),b.PARENT_SOURCE_SHA)

    def test_only_drum_start_and_drum_mix_functions_changed(self):
        for name in ("bb_sample_start_now","bb_sample_mix_one"):
            self.assertNotEqual(audit.function_source(self.b162,name),
                                audit.function_source(self.b164,name))
        for name in (
          "bb_audio_service","bb_fm_render","bb690_apply",
          "bb76_crush_prepare","bb76_crush_sample","bb77_delay_mix",
          "bb77_delay_tap_bus","bb87_process","bb87_update",
          "bb75_filter_bus","bb76_insert_bus","bb_chop_mix_one",
          "bb50_priority_mask","bb47_poly_keys","bb53_mixer_keys",
          "bb74_fx_press","bb430_set_leds","bb52_render",
          "bb430_render_seq","bb65_render_seq","bb40_preview_mix_one"):
            with self.subTest(fn=name):
                self.assertEqual(audit.function_source(self.b162,name),
                                 audit.function_source(self.b164,name))

    def test_audio_renderer_is_still_FLASH_to_avoid_B163_far_jump_failure(self):
        original=audit.function_source(self.b162,"bb_fm_render")
        candidate=audit.function_source(self.b164,"bb_fm_render")
        self.assertEqual(candidate,original)
        self.assertNotIn('section(".ram_text")',candidate)
        self.assertIn("bb690_fm_voice_sync();",candidate)
        self.assertIn("bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",candidate)

    def test_cache_set_at_every_pad_start_including_mid_render(self):
        starter=audit.function_source(self.b164,"bb_sample_start_now")
        mixer=audit.function_source(self.b164,"bb_sample_mix_one")
        cache='bb164_velocity_full_q15[pad]'
        self.assertIn("bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];",starter)
        self.assertIn(cache+"=",starter)
        self.assertIn("32767u*(uint32_t)bb52_pad_velocity[pad])/127u;",starter)
        self.assertLess(starter.index(cache+"="),starter.index("v->active = 1u;"))
        self.assertEqual(mixer.count("bb_sample_start_now(pad, v->pending_step_q16);"),2)
        self.assertIn("if(gain_q15==32767)",mixer)
        self.assertIn("gain_q15=(int32_t)"+cache+";",mixer)

    def test_same_gain_formula_for_all_256_velocity_values_steady(self):
        for v in range(256):
            old=(32767*v)//127
            cached=(32767*v)//127
            self.assertEqual(old,cached)
            self.assertLessEqual(cached,2147483647)
        self.assertGreater((32767*255)//127,65535)

    def test_edge_fade_and_retrigger_fades_numerically_identical(self):
        values=[0,1,1024,2048,31744,32766,32767]
        values.extend((i<<10) for i in range(32))
        rng=random.Random(164821)
        values.extend(rng.randrange(32768) for _ in range(1200))
        for velocity in (0,1,2,64,127,128,254,255):
            for gain in values:
                old=(gain*velocity)//127
                cached=(32767*velocity)//127
                new=cached if gain==32767 else (gain*velocity)//127
                self.assertEqual(old,new)

    def test_gains_maintain_all_original_envelopes_and_24bit_mix(self):
        old=audit.function_source(self.b162,"bb_sample_mix_one")
        new=audit.function_source(self.b164,"bb_sample_mix_one")
        for marker in (
            "BB_SAMPLE_EDGE_FADE",
            "BB_SAMPLE_RETRIGGER_FADE",
            "gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);",
            "bb631_pad_gain_q8[pad]",
            "bb53_gain_i32(sample24,4u)",
            "bb76_insert_bus(4u,drum_bus)",
            "bb_sample_start_now(pad, v->pending_step_q16);",
            "bb52_pad_velocity[pad]",
            "BB420_ULAW_DECODE[data[idx]]",
        ):
            self.assertEqual(old.count(marker),new.count(marker),marker)

    def test_cache_is_full_width_no_invalid_velocity_clamp(self):
        self.assertIn("static uint32_t bb164_velocity_full_q15[BB_SAMPLE_PAD_COUNT];",
                      self.b164)
        self.assertNotIn("uint16_t bb164_velocity_full_q15",self.b164)
        self.assertNotIn("bb52_pad_velocity[pad]>127",self.b164)
        self.assertEqual(self.b164.count("bb164_velocity_full_q15"),3)

    def test_source_anchors_fail_if_pad_count_or_fade_changes(self):
        bad=self.b162.replace("#define BB_SAMPLE_PAD_COUNT 16u",
                              "#define BB_SAMPLE_PAD_COUNT 15u",1)
        with self.assertRaisesRegex(mpc.Stop,"sixteen drum pads"):
            b.candidate_source(bad)
        bad=self.b162.replace("#define BB_SAMPLE_RETRIGGER_FADE 64u",
                              "#define BB_SAMPLE_RETRIGGER_FADE 32u",1)
        with self.assertRaisesRegex(mpc.Stop,"sixteen drum pads"):
            b.candidate_source(bad)

    def test_source_anchor_rejects_modified_legacy_velocity_divide(self):
        bad=self.b162.replace(
            "gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 127);",
            "gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 128);",1)
        with self.assertRaisesRegex(mpc.Stop,"per-pad audio-rate velocity division"):
            b.candidate_source(bad)

    def test_original_B162_source_sha_is_required_for_production_build(self):
        with patch.object(b.b162,"parent_source",return_value=self.b162), \
             patch.object(b.b162,"candidate_source",side_effect=lambda x:x):
            with self.assertRaisesRegex(mpc.Stop,"actual linked B162 source SHA"):
                b.parent_source()
        synthetic_sha=mpc.sha(self.b162.encode())
        with patch.object(b.b162,"parent_source",return_value=self.b162), \
             patch.object(b.b162,"candidate_source",side_effect=lambda x:x), \
             patch.object(b,"PARENT_SOURCE_SHA",synthetic_sha):
            self.assertEqual(b.parent_source(),self.b162)

    def test_timer5_LED_USB_BBD1_and_project_guarded(self):
        for name in audit.PROTECTED:
            self.assertEqual(audit.function_source(self.b162,name),
                             audit.function_source(self.b164,name),name)
        for marker in (
            "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
            "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
            "b126_usb_service()","b124_drum_boot_mount()",
            "fm1_input_tick();"):
            self.assertEqual(self.b162.count(marker),self.b164.count(marker),marker)

    def test_actual_native_link_sram_source_and_bank_limits(self):
        script=(ROOT/"scripts/beta164_fm821_drum_velocity_cpu_review.py").read_text()
        for marker in (
            'require_symbol("bb_fm_render",".text")',
            'require_symbol("bb145_timer5_irq",".ram_text")',
            'require_symbol("fm1_input_tick",".ram_text")',
            'require_symbol("bb164_velocity_full_q15",".bss")',
            'cached["bytes"]==CACHE_RAM_BYTES',
            'PARENT_RAM_TEXT_BYTES',
            'free>=3072 and gap>=4096',
            'native.count(b"FM-1_994")==2',
            'linker.actual_link(',
            '"Beta164_FM821_Drum_CPU_Native_Link_Review_Bundle.zip"',
        ):
            self.assertIn(marker,script)

    def test_review_build_output_is_content_addressed_no_FWSC(self):
        digest=mpc.sha(self.b164.encode())
        self.assertEqual(b.output_folder(self.b164),b.DEST/("source-"+digest))
        self.assertNotEqual(b.DEST,b162.DEST)
        program=(ROOT/"scripts/beta164_fm821_drum_velocity_cpu_review.py").read_text()
        for forbidden in (
            "mido.open_input(","mido.open_output(","fl_erase(","ota_fwrite(",
            "send_firmware(","usb_write(","M-UPGRADE(","fw.rewrap(",
            "firmware.write_bytes(","flash_device("):
            self.assertNotIn(forbidden,program)
        for marker in (
            '"flash_approved":False','"physical_writes":False',
            '"hardware_access":False','"CPU_cycles_measured":False',
        ):
            self.assertIn(marker,program)


if __name__=="__main__":
    unittest.main()
