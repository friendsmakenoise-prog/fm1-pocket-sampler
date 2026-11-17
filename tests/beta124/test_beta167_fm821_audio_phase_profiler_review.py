"""B167 FM821 phase profiling: source-only/audio-immutability tests.

Historical synthetic input is a fixture ONLY; actual native build
requires real B164 SHA at every regeneration.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta167_fm821_audio_phase_profiler_review as b
import beta164_fm821_drum_velocity_cpu_review as b164
import beta162_fm821_cpu_bypass_review as b162
import beta158_fm820_fx_context_seq_glow_review as b158
import beta155_fm819_fx_return_glow_review as b155
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as base
import beta138_fm816_led_lcd_audit as audit


class B167FM821ProfilerReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        s=base.variant_source(s,"combined")
        s=b147.variants(s,"combined")
        s=b152.candidate_source(s)
        s=b155.candidate_source(s)
        s=b158.candidate_source(s)
        s=b162.candidate_source(s)
        cls.b164=b164.candidate_source(s)
        cls.b167=b.candidate_source(cls.b164)

    def test_native_source_and_firmware_lineage_are_pinned(self):
        self.assertEqual(b.PARENT_C_SHA,
            "37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12")
        self.assertEqual(b.PARENT_NATIVE_SHA,
            "23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d")
        self.assertEqual((b.PARENT_NATIVE_BYTES,b.PARENT_FREE_RAM,b.PARENT_FAST_CODE,
                          b.PARENT_BANK_GAP),(345904,10800,10572,6064))
        self.assertEqual(b.NEW_RAM_COUNTER_BYTES,24)
        self.assertNotEqual(base.sha(self.b164.encode()),b.PARENT_C_SHA)

    def test_real_parent_build_refuses_old_source_fixture(self):
        with patch.object(b.parent,"parent_source",return_value=self.b164), \
             patch.object(b.parent,"candidate_source",side_effect=lambda x:x):
            with self.assertRaisesRegex(base.Stop,"real B164 C SHA"):
                b.parent_source()
        with patch.object(b.parent,"parent_source",return_value=self.b164), \
             patch.object(b.parent,"candidate_source",side_effect=lambda x:x), \
             patch.object(b,"PARENT_C_SHA",base.sha(self.b164.encode())):
            self.assertEqual(b.parent_source(),self.b164)

    def test_only_five_functions_affected_by_instrumentation(self):
        changed={"bb_fm_render","bb_audio_service","bb49_perf_controls",
                 "bb49_render_perf","bb_fm_from_keys"}
        for name in changed:
            with self.subTest(name=name):
                self.assertNotEqual(audit.function_source(self.b164,name),
                                    audit.function_source(self.b167,name))
        for name in (
            "bb_sample_start_now","bb_sample_mix_one","bb77_delay_mix",
            "bb77_delay_tap_bus","bb87_process","bb75_filter_bus",
            "bb76_crush_sample","bb76_crush_prepare","bb686_gain_sample",
            "bb690_apply","bb690_fm_voice_sync",
            "bb52_render","bb430_set_leds","bb74_fx_press",
            "bb430_render_seq","bb65_render_seq","bb40_preview_mix_one"):
            with self.subTest(name=name):
                self.assertEqual(audit.function_source(self.b164,name),
                                 audit.function_source(self.b167,name))

    def test_source_changes_are_reversible_and_preserve_signal_math(self):
        a=audit.function_source(self.b164,"bb_fm_render")
        n=audit.function_source(self.b167,"bb_fm_render")
        self.assertEqual(n.count("bb_msfa_voice_compute("),
                         a.count("bb_msfa_voice_compute("))
        for marker in (
            "bb_msfa_voice_compute(&bb58_voice5,bb58_block5);",
            "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",
            "bb690_apply(raw[j],j)",
            "bb77_delay_mix((int64_t)s)",
            "bb_sample_mix_one(s)",
            "bb_chop_mix_one(s)",
            "bb87_process(&music,&drums);",
            "if(raw[j]==0 && !bb55_fade_left[j])",
        ):
            self.assertEqual(n.count(marker),a.count(marker),marker)
        self.assertNotIn('section(".ram_text")',n)

    def test_voice_and_mix_timestamps_bracket_correct_work(self):
        n=audit.function_source(self.b167,"bb_fm_render")
        anchors=("bb167_t=fm1_ticks();",
                 "bb690_fm_voice_sync();",
                 "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",
                 "bb59_track_voice_peaks(active);",
                 "bb167_synth_ticks+=fm1_ticks()-bb167_t;",
                 "for(i=0u;i<BB_MSFA_N;i++,pos++)",
                 "bb77_delay_mix((int64_t)s);",
                 "bb167_mix_ticks+=fm1_ticks()-bb167_t;")
        for a,c in zip(anchors,anchors[1:]):
            self.assertLess(n.index(a),n.index(c),(a,c))
        self.assertEqual(n.count("bb167_synth_ticks+="),1)
        self.assertEqual(n.count("bb167_mix_ticks+="),1)
        self.assertEqual(n.count("bb167_t=fm1_ticks();"),2)

    def test_late_render_is_not_claimed_as_dma_underrun(self):
        n=audit.function_source(self.b167,"bb_audio_service")
        self.assertIn("if(us>=5805u && bb167_late_render_count!=0xFFFFFFFFu)",n)
        self.assertIn("bb167_late_render_count++;",n)
        self.assertLess(n.index("bb_fm_render(&bb_abuf[half * BB_HALF_WORDS]);"),
                        n.index("bb167_late_render_count++;"))
        self.assertLess(n.index("bb167_late_render_count++;"),
                        n.index("bb_audio_ack_half();"))
        self.assertIn("NOT confirmed DMA underruns",n)

    def test_ui_shows_three_distinct_highwaters_and_retains_fmus(self):
        n=audit.function_source(self.b167,"bb49_render_perf")
        self.assertIn('char status[17]="S0000 M0000 L000";',n)
        self.assertIn('bb903_text(px,sy,8u,201u,status,BB_GREEN,1);',n)
        self.assertIn('bb903_text(px,sy,144u,220u,"FMUS",BB_GREEN,1);',n)
        self.assertIn('bb591_drawn_us=bb_fm_peak_us;',n)
        self.assertIn("bb167_drawn_synth=bb167_synth_peak_us;",n)
        self.assertIn("bb167_drawn_late=bb167_late_render_count;",n)

    def test_ui_refresh_never_overwrites_dma_on_busy_audio(self):
        n=audit.function_source(self.b167,"bb49_perf_controls")
        self.assertIn("bb167_drawn_synth!=bb167_synth_peak_us",n)
        self.assertIn("bb167_drawn_mix!=bb167_mix_peak_us",n)
        self.assertIn("bb167_drawn_late!=bb167_late_render_count",n)
        for marker in (
            "uint8_t quiet=(uint8_t)(!fm1_in.notes && bb40_audio_idle());",
            "if(quiet &&",
            "!(bb903_dirty_mask&BB136_STATUS_PHYSICAL_MASK)",
            "!(bb903_prepared && bb903_prepared_strip>=13u)",
        ):
            self.assertIn(marker,n)

    def test_peak_reset_coherent_across_all_three_sources(self):
        n=audit.function_source(self.b167,"bb49_perf_controls")
        self.assertIn("bb167_synth_peak_us=0u;",n)
        self.assertIn("bb167_mix_peak_us=0u;",n)
        self.assertIn("bb167_late_render_count=0u;",n)
        n=audit.function_source(self.b167,"bb_fm_from_keys")
        self.assertIn("bb167_synth_peak_us=0u;",n)
        self.assertIn("bb167_late_render_count=0u;",n)
        self.assertIn("bb_fm_peak_us=0u;",n)
        self.assertIn("bb_fm_peak_us = 0;\n    bb167_synth_peak_us=0u;",
                      self.b167)

    def test_protected_paths_and_six_voices_unchanged(self):
        for name in audit.PROTECTED:
            if name in ("bb_fm_render","bb_audio_service","bb49_perf_controls",
                        "bb49_render_perf","bb_fm_from_keys"):continue
            self.assertEqual(audit.function_source(self.b164,name),
                             audit.function_source(self.b167,name),name)
        for marker in ("bb145_timer5_begin();",
                       "bb152_irq_dim[i]=fm1_led_dim[i];",
                       "b126_usb_service()","b124_drum_boot_mount()",
                       "#define FM1_GLOW_NS 6000u"):
            self.assertEqual(self.b164.count(marker),self.b167.count(marker))

    def test_stops_if_critical_render_order_changed(self):
        changed=self.b164.replace("bb77_delay_mix((int64_t)s);",
            "bb77_delay_mix((int64_t)s+1);",1)
        with self.assertRaisesRegex(base.Stop,"original phase ordering drifted"):
            b.instrument_render(changed)
        changed=self.b164.replace("bb690_fm_voice_sync();",
            "bb690_fm_voice_sync_extra();",1)
        with self.assertRaisesRegex(base.Stop,"six FM voices"):
            b.instrument_render(changed)

    def test_stops_if_ui_or_audio_service_modified(self):
        changed=self.b164.replace("bb_fm_peak_us=0u;bb59_peak_active=0u;",
            "bb_fm_peak_us=1u;bb59_peak_active=0u;",1)
        with self.assertRaisesRegex(base.Stop,"FMUS reset"):
            b.add_display(b.add_counters(changed))
        changed=self.b164.replace("bb_audio_ack_half(); bb_audio_halves++;",
            "bb_audio_ack_half(); bb_audio_halves+=2;",1)
        with self.assertRaisesRegex(base.Stop,"audio callback"):
            b.instrument_service(changed)

    def test_host_only_no_fwsc_usb_nor_or_hardware_access(self):
        program=(ROOT/"scripts/beta167_fm821_audio_phase_profiler_review.py").read_text()
        for marker in ("fl_erase(","ota_fwrite(","mido.open_input(",
                       "mido.open_output(","usb_write(","M-UPGRADE(",
                       "fw.rewrap(","send_firmware(","flash_device("):
            self.assertNotIn(marker,program)
        for marker in ('"physical_writes":False','"flash_approved":False',
                       '"hardware_access":False','"CPU_improvement_measured":False',
                       'unique("bb_fm_render",".text")',
                       'unique("bb145_timer5_irq",".ram_text")',
                       'free>=3072 and gap>=4096',
                       '"Beta167_FM821_Audio_Phase_Profiler_Native_Review_Bundle.zip"'):
            self.assertIn(marker,program)

    def test_outputs_sha_addressed_not_older_builder_overwrite(self):
        digest=base.sha(self.b167.encode())
        self.assertEqual(b.output_folder(self.b167),b.DEST/("source-"+digest))
        self.assertNotEqual(b.DEST,b164.DEST)
        self.assertEqual(b.LATE_RENDER_US,5805)

if __name__=="__main__":
    unittest.main()
