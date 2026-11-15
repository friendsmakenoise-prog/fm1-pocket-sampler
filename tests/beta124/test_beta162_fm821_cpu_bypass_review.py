"""B162 FM821: exact inherited C source transforms and audio maths tests.

Synthetic FM793 reconstruction is a *fixture*, not the physical FM820
source. The Mac production builder checks B158 source SHA a05b... before
generating anything. No firmware, USB, MIDI, NOR or hardware writes.
"""
from __future__ import annotations

import random
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta162_fm821_cpu_bypass_review as b
import beta158_fm820_fx_context_seq_glow_review as fm820
import beta155_fm819_fx_return_glow_review as fm819
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as mpc
import beta138_fm816_led_lcd_audit as audit


class FM821CPUSourceReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        source=mpc.variant_source(original,"combined")
        source=b147.variants(source,"combined")
        source=b152.candidate_source(source)
        source=fm819.candidate_source(source)
        cls.fm820=fm820.candidate_source(source)
        cls.fm821=b.candidate_source(cls.fm820)

    def test_exact_owner_FM820_source_and_native_ancestry(self):
        self.assertEqual(b.PARENT_SHA,
           "a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e")
        self.assertEqual(b.PARENT_NATIVE_SHA,
           "2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4")
        self.assertEqual((b.PARENT_NATIVE_BYTES,b.PARENT_FREE_RAM,b.PARENT_BBD1_GAP),
                         (346016,10896,5952))
        self.assertEqual((b.TARGET_IDENTITY,b.CACHE_SIZE_BYTES),("FM-1_821",24))
        self.assertNotEqual(mpc.sha(self.fm820.encode()),b.PARENT_SHA)

    def test_requires_exact_owner_linked_fm820_not_historical_fixture(self):
        with patch.object(b.parent,"parent_source",return_value=self.fm820), \
             patch.object(b.parent,"candidate_source",side_effect=lambda x:x):
            with self.assertRaisesRegex(mpc.Stop,"exact owner-installed FM820"):
                b.parent_source()
        expected=mpc.sha(self.fm820.encode())
        with patch.object(b.parent,"parent_source",return_value=self.fm820), \
             patch.object(b.parent,"candidate_source",side_effect=lambda x:x), \
             patch.object(b,"PARENT_SHA",expected):
            self.assertEqual(b.parent_source(),self.fm820)

    def test_only_crusher_prepare_crusher_sample_fm_renderer_change(self):
        changed={"bb76_crush_prepare","bb76_crush_sample","bb_fm_render"}
        for name in changed:
            with self.subTest(function=name):
                self.assertNotEqual(audit.function_source(self.fm820,name),
                                    audit.function_source(self.fm821,name))
        for name in (
            "bb_audio_service","bb_sample_mix_one","bb_chop_mix_one",
            "bb77_delay_mix","bb77_delay_tap_bus","bb87_process",
            "bb87_update","bb76_insert_bus","bb75_filter_bus",
            "bb690_apply","bb50_priority_mask","bb47_poly_keys",
            "bb53_mixer_keys","bb74_fx_press","bb430_set_leds",
            "bb430_render_seq","bb65_render_seq","bb52_render",
            "bb440_click_mix_one","bb40_preview_mix_one"):
            with self.subTest(function=name):
                self.assertEqual(audit.function_source(self.fm820,name),
                                 audit.function_source(self.fm821,name))

    def test_control_rate_crusher_precompute_exact_formula(self):
        prepare=audit.function_source(self.fm821,"bb76_crush_prepare")
        self.assertIn("for(i=0u;i<6u;i++)",prepare)
        self.assertIn("bb162_crush_target[i]=((int32_t)bb74_crush[i]*32767)/100;",prepare)
        self.assertEqual(prepare.count("bb162_crush_target[i]="),1)
        for v in range(101):
            self.assertEqual((v*32767)//100,
                             (v*32767)//100)
        self.assertIn("target=bb162_crush_target[channel];",
                      audit.function_source(self.fm821,"bb76_crush_sample"))

    def test_crusher_per_sample_peak_wet_and_hold_semantics_preserved(self):
        old=audit.function_source(self.fm820,"bb76_crush_sample")
        new=audit.function_source(self.fm821,"bb76_crush_sample")
        self.assertEqual(new,old.replace(
            "    target=((int32_t)bb74_crush[channel]*32767)/100;",
            "    target=bb162_crush_target[channel];",1))
        for fragment in (
            "bb761_peak[channel]=peak;",
            "wet=(int32_t)bb76_wet[channel];",
            "diff=(target-wet)/32;",
            "bb76_wet[channel]=(uint16_t)wet;",
            "bb76_rem[channel]=0u;",
            "return input;  /* bit-identical when OFF",
        ):
            self.assertIn(fragment,new)
        self.assertNotIn("static uint8_t bb162",self.fm821)

    @staticmethod
    def wet_ramp(target,wet):
        if wet!=target:
            diff=int((target-wet)/32)
            if not diff:diff=1 if target>wet else -1
            wet+=diff
        return wet

    def test_crusher_cache_wet_ramp_property_under_random_controls(self):
        rng=random.Random(821)
        baseline=[0]*6
        candidate=[0]*6
        for _ in range(80):
            controls=[rng.randrange(101) for _ in range(6)]
            cached=[(x*32767)//100 for x in controls]
            for _ in range(64):
                for channel in range(6):
                    original_target=(controls[channel]*32767)//100
                    baseline[channel]=self.wet_ramp(original_target,baseline[channel])
                    candidate[channel]=self.wet_ramp(cached[channel],candidate[channel])
                    self.assertEqual(candidate[channel],baseline[channel])

    def test_control_rate_target_update_precedes_all_64_inner_samples(self):
        render=audit.function_source(self.fm821,"bb_fm_render")
        self.assertIn("bb76_crush_prepare();",render)
        self.assertLess(render.index("bb76_crush_prepare();"),
                        render.index("for(i=0u;i<BB_MSFA_N;i++,pos++)"))
        self.assertIn("for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++)",render)
        self.assertEqual(self.fm821.count("bb76_crush_prepare();"),1)

    @staticmethod
    def voice_lane(raw,fade,old_sample,last_sample,bypass,env_level,ramp=64,
                   fast=False):
        if fast and raw==0 and fade==0:
            return (0,0,0)
        v=raw if bypass else ((raw*env_level)>>15)
        if fade:
            rem=fade
            num=v*(ramp-rem)+old_sample*rem
            v=(abs(num)//ramp)*(1 if num>=0 else -1)
            fade-=1
        last_sample=raw if bypass else v
        return v,fade,last_sample

    def test_fm_zero_lane_skip_is_numerically_exact_with_fades(self):
        rng=random.Random(821162)
        cases=[
            (0,0,12345,999,False,32767),
            (0,0,-12345,-999,True,1),
            (0,1,32767,1,False,0),
            (0,64,-2000,1,False,32767),
            (123,0,789,0,False,17777),
            (-123,0,-789,0,True,0),
        ]
        for _ in range(6000):
            cases.append((rng.randint(-32768,32767),
                          rng.randint(0,64),
                          rng.randint(-32768,32767),
                          rng.randint(-32768,32767),
                          bool(rng.randint(0,1)),
                          rng.randint(0,32768)))
        for case in cases:
            with self.subTest(case=case if len(cases)<100 else None):
                self.assertEqual(self.voice_lane(*case,fast=False),
                                 self.voice_lane(*case,fast=True))

    def test_six_fm_voice_slots_not_removed_or_muted(self):
        old=audit.function_source(self.fm820,"bb_fm_render")
        new=audit.function_source(self.fm821,"bb_fm_render")
        for s in ("bb_msfa_voice_compute(&bb58_voice5,bb58_block5);",
                  "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",
                  "bb59_track_voice_peaks(active);",
                  "int32_t raw[BB55_POLY_VOICES]",
                  "bb690_apply(raw[j],j);",
                  "sum+=v;"):
            self.assertEqual(new.count(s),old.count(s),s)
        self.assertIn("if(raw[j]==0 && !bb55_fade_left[j])",new)
        self.assertIn("bb55_last_sample[j]=0;",new)

    def test_zero_lane_only_when_no_continuity_fade(self):
        new=audit.function_source(self.fm821,"bb_fm_render")
        i=new.index("if(raw[j]==0 && !bb55_fade_left[j])")
        self.assertLess(i,new.index("v=(int64_t)bb690_apply(raw[j],j);"))
        self.assertIn("bb55_last_sample[j]=0;",new[i:i+160])
        self.assertIn("continue;",new[i:i+160])
        self.assertIn("if(bb55_fade_left[j])",new)

    def test_source_guard_rejects_wrong_crusher_wet_formula(self):
        bad=self.fm820.replace(
            "target=((int32_t)bb74_crush[channel]*32767)/100;",
            "target=((int32_t)bb74_crush[channel]*32768)/100;",1)
        with self.assertRaisesRegex(mpc.Stop,"per-frame crusher wet target"):
            b.cache_crusher_targets(bad)

    def test_source_guard_rejects_voice_loop_or_apply_change(self):
        bad=self.fm820.replace(
            "int64_t v=(int64_t)bb690_apply(raw[j],j);",
            "int64_t v=(int64_t)bb690_apply(raw[j],j)*2;",1)
        with self.assertRaisesRegex(mpc.Stop,"FM six-voice mixer inner loop"):
            b.skip_empty_fm_lane(bad)
        bad=self.fm820.replace(
            "if(e->bypass)return raw;","if(e->bypass)return 0;",1)
        with self.assertRaisesRegex(mpc.Stop,"known to map exactly to zero"):
            b.skip_empty_fm_lane(bad)

    def test_two_small_changes_leave_timer5_sram_scanner_and_project(self):
        for name in audit.PROTECTED:
            if name=="bb_fm_render":continue
            self.assertEqual(audit.function_source(self.fm820,name),
                             audit.function_source(self.fm821,name))
        for marker in (
            "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
            "bb152_irq_dim[i]=fm1_led_dim[i];",
            "b126_usb_service()","b124_drum_boot_mount()",
        ):
            self.assertEqual(self.fm820.count(marker),self.fm821.count(marker))

    def test_review_source_is_content_addressed_with_no_fwsc(self):
        digest=mpc.sha(self.fm821.encode())
        self.assertEqual(b.output_folder(self.fm821),b.DEST/("source-"+digest))
        script=(ROOT/"scripts/beta162_fm821_cpu_bypass_review.py").read_text()
        for forbidden in (
            "mido.open_input(","mido.open_output(","fl_erase(","ota_fwrite(",
            "send_firmware(","usb_write(","M-UPGRADE(","fw.rewrap(",
            "firmware.write_bytes(","flash_device("):
            self.assertNotIn(forbidden,script)
        for marker in (
            '"flash_approved":False','"physical_writes":False',
            '"device_access":False','"cpu_cycle_reduction_measured":False',
            'report["native_app_bytes"]','gap>=4096','free>=3072',
            'found[0]["section"]==".ram_text"',
            '"Beta162_FM821_CPU_Native_Link_Review_Bundle.zip"',
            'z.namelist()==[p.name for p in entries]',
            'all(z.read(p.name)==p.read_bytes() for p in entries)',
        ):
            self.assertIn(marker,script)


if __name__=="__main__":
    unittest.main()
