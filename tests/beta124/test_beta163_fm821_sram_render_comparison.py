"""B163 FM821: SRAM renderer experiment, strict source equivalence and gates.

Rebuilds historical source only as a synthetic test fixture. Production
source is authenticated by exact uploaded Mac B162 SHA and B158 ancestry.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta163_fm821_sram_render_comparison as b
import beta162_fm821_cpu_bypass_review as b162
import beta158_fm820_fx_context_seq_glow_review as fm820
import beta155_fm819_fx_return_glow_review as fm819
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as mpc
import beta138_fm816_led_lcd_audit as audit


class FM821SRAMReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        source=mpc.variant_source(original,"combined")
        source=b147.variants(source,"combined")
        source=b152.candidate_source(source)
        source=fm819.candidate_source(source)
        source=fm820.candidate_source(source)
        cls.b162=b162.candidate_source(source)
        cls.b163=b.candidate_source(cls.b162)

    def test_uploaded_native_and_actual_b162_sha_pinned(self):
        self.assertEqual(b.PARENT_SOURCE_SHA,
            "772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e")
        self.assertEqual(b.PARENT_NATIVE_SHA,
            "cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016")
        self.assertEqual((b.PARENT_NATIVE_BYTES,b.PARENT_RAM_FREE,
                          b.PARENT_RAM_TEXT_BYTES,b.PARENT_BBD1_GAP),
                         (345952,10864,10572,6016))
        self.assertNotEqual(mpc.sha(self.b162.encode()),b.PARENT_SOURCE_SHA)

    def test_production_parent_refuses_synthetic_historical_build(self):
        with patch.object(b.b162,"parent_source",return_value=self.b162), \
             patch.object(b.b162,"candidate_source",side_effect=lambda x:x):
            with self.assertRaisesRegex(mpc.Stop,"uploaded B162 native source SHA"):
                b.parent_source()
        expected=mpc.sha(self.b162.encode())
        with patch.object(b.b162,"parent_source",return_value=self.b162), \
             patch.object(b.b162,"candidate_source",side_effect=lambda x:x), \
             patch.object(b,"PARENT_SOURCE_SHA",expected):
            self.assertEqual(b.parent_source(),self.b162)

    def test_exactly_one_function_attribute_changes_and_reverses(self):
        self.assertEqual(self.b162.count(b.OLD),1)
        self.assertEqual(self.b163.count(b.NEW),1)
        self.assertEqual(self.b163,self.b162.replace(b.OLD,b.NEW,1))
        self.assertEqual(self.b163.replace(b.NEW,b.OLD,1),self.b162)
        self.assertEqual(audit.function_source(self.b163,b.RENDER_FUNC).replace(
            b.NEW,b.OLD,1),audit.function_source(self.b162,b.RENDER_FUNC))

    def test_all_protected_audio_and_lcd_functions_unchanged(self):
        for name in audit.PROTECTED:
            if name==b.RENDER_FUNC:continue
            with self.subTest(name=name):
                self.assertEqual(audit.function_source(self.b162,name),
                                 audit.function_source(self.b163,name))
        for name in (
            "bb_audio_service","bb_sample_mix_one","bb_chop_mix_one",
            "bb77_delay_mix","bb77_delay_tap_bus","bb87_process",
            "bb87_update","bb76_crush_prepare","bb76_crush_sample",
            "bb76_insert_bus","bb75_filter_bus","bb690_apply",
            "bb50_priority_mask","bb47_poly_keys","bb430_set_leds",
            "bb74_fx_press","bb52_render","bb903_lcd_ready",
        ):
            with self.subTest(name=name):
                self.assertEqual(audit.function_source(self.b162,name),
                                 audit.function_source(self.b163,name))

    def test_all_six_voice_math_and_fades_identical(self):
        for marker in (
           "bb_msfa_voice_compute(&bb58_voice5,bb58_block5);",
           "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",
           "if(raw[j]==0 && !bb55_fade_left[j])",
           "bb55_last_sample[j]=0;",
           "bb690_apply(raw[j],j);",
           "bb59_track_voice_peaks(active);",
           "s=bb_sample_mix_one(s);",
           "bb87_process(&music,&drums);",
           "bb77_delay_mix((int64_t)s);",
        ):
            self.assertEqual(self.b163.count(marker),self.b162.count(marker),marker)

    def test_all_original_led_buttons_timer_and_bbd1_markers(self):
        for marker in (
            "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
            "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
            "b126_usb_service()","b124_drum_boot_mount()",
            "fm1_input_tick();","bb162_crush_target[6]",
        ):
            self.assertEqual(self.b162.count(marker),self.b163.count(marker),marker)

    def test_reject_changed_c_signature_or_missing_cpu_optimisation(self):
        bad=self.b162.replace(b.OLD,
            'static __attribute__((inline,used)) void bb_fm_render(int32_t *out)\n{',1)
        with self.assertRaisesRegex(mpc.Stop,"one exact B162 renderer signature"):
            b.candidate_source(bad)
        bad=self.b162.replace("bb162_crush_target[6]","bb162_crush_target[5]",1)
        with self.assertRaisesRegex(mpc.Stop,"two CPU changes"):
            b.candidate_source(bad)

    def test_rejects_duplicate_renderer_declaration(self):
        bad=self.b162+"\n"+b.OLD
        with self.assertRaisesRegex(mpc.Stop,"one exact B162 renderer signature"):
            b.candidate_source(bad)

    def test_native_link_guard_requires_sram_code_isr_and_margins(self):
        code=(ROOT/"scripts/beta163_fm821_sram_render_comparison.py").read_text()
        for marker in (
            'renderer=one(RENDER_FUNC,".ram_text")',
            'one(name,".ram_text")',
            'one("bb162_crush_target",".bss")',
            'renderer["bytes"]>=3000',
            'sections[".ram_text"]["bytes"]<=24576',
            'free>=3072 and gap>=4096',
            'native.count(b"FM-1_994")==2',
            'origin.previous.stage_fm812_validator(',
            'linker.actual_link(',
            '"Beta163_FM821_SRAM_Native_Link_Review_Bundle.zip"',
        ):
            self.assertIn(marker,code)

    def test_no_fwsc_no_hardware_actions(self):
        code=(ROOT/"scripts/beta163_fm821_sram_render_comparison.py").read_text()
        for bad in (
           "ota_fwrite(","fl_erase(","mido.open_input(","mido.open_output(",
           "usb_write(","send_firmware(","flash_device(","M-UPGRADE(",
           "fw.rewrap(","shutil.copyfile(",
        ):
            self.assertNotIn(bad,code)
        for marker in (
           '"flash_approved":False','"physical_writes":False',
           '"hardware_access":False','"audio_deadline_or_CPU_gain_measured":False',
        ):
            self.assertIn(marker,code)

    def test_build_folder_is_content_addressed_and_separate(self):
        digest=mpc.sha(self.b163.encode())
        self.assertEqual(b.output_folder(self.b163),b.DEST/("source-"+digest))
        self.assertNotEqual(b.DEST,b162.DEST)


if __name__=="__main__":
    unittest.main()
