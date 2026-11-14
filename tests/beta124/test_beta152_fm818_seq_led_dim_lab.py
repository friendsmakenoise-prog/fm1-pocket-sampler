"""B152 FM818 16-row Drum SEQ text + per-page native dim LED regression.

Uses exact reference FM793 + original FM816 B138/B147 transformations;
no native link, no device, no USB, no firmware package, no flash.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta152_fm818_seq_led_dim_lab as b
import beta136_fm816_mpc_review as mpc
import beta147_fm816_timer5_shared_inline_lab as prior
import beta138_fm816_led_lcd_audit as audit


class SourceReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        cls.base=mpc.variant_source(original,"combined")
        cls.previous=prior.variants(cls.base,"combined")
        cls.new=b.candidate_source(cls.previous)

    def test_fixture_provenance_distinct_from_owner_linked_source(self):
        # This offline fixture starts at FM793_verified_source.c so its
        # bytes are NOT the native B147 link source! The real B147 native
        # path starts at the verified Beta126 generated source, then B138.
        # Never modify EXPECTED_B147_SOURCE to satisfy this fixture.
        self.assertEqual(b.parent.sha(self.previous.encode()),
          "841d23b724add054e5df298040eb75086cc5a6db92f8f6ed974aaf4aa371882b")
        self.assertEqual(b.EXPECTED_B147_SOURCE,
          "a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd")
        self.assertNotEqual(b.parent.sha(self.previous.encode()),
                            b.EXPECTED_B147_SOURCE)
        self.assertEqual(b.EXPECTED_B147_NATIVE,
          "fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c")
        self.assertEqual(b.BASE_NATIVE_BYTES,345864)
        self.assertEqual(b.BASE_RAM_FREE,10928)
        self.assertEqual(b.BASE_GAP,6104)

    def test_production_provenance_gate_rejects_wrong_native_parent(self):
        # Unit-test the production source-hash gate without requiring
        # the Mac's already linked Beta126/B138 review artifacts.
        fixture_sha=b.parent.sha(self.previous.encode())
        with (patch.object(b.b147,"verified_parent",
                           return_value=(None,None,self.base)),
              patch.object(b.b147,"_pin_hal"),
              patch.object(b,"EXPECTED_B147_SOURCE",fixture_sha)):
            self.assertEqual(b.parent_source(),self.previous)
        with (patch.object(b.b147,"verified_parent",
                           return_value=(None,None,self.base)),
              patch.object(b.b147,"_pin_hal")):
            with self.assertRaisesRegex(b.parent.Stop,
                                        "owner-proven B147 combined source changed"):
                b.parent_source()

    def test_16_pixel_row29_nav_is_rendered_in_both_intersecting_strips(self):
        # Physical strip y16..31 covers top 3 glyph rows; y32..47
        # covers bottom 4. The old threshold >44 skipped the first
        # strip entirely and matches owner's half-height photo.
        original=audit.function_source(self.previous,"bb52_render")
        updated=audit.function_source(self.new,"bb52_render")
        self.assertIn("if(sy<168u && sy+BB903_STRIP_H>44u){",original)
        self.assertIn("if(sy<168u && sy+BB903_STRIP_H>29u){",updated)
        self.assertEqual(
            updated,
            original.replace("sy+BB903_STRIP_H>44u",
                             "sy+BB903_STRIP_H>29u",1))
        self.assertTrue(16+16>29)
        self.assertTrue(32+16>29)
        self.assertFalse(0+16>29)
        self.assertNotIn("sy+BB903_STRIP_H>44u",updated)

    def test_all_three_sequencers_remain_musically_identical(self):
        for name in ("bb430_render_seq","bb65_render_seq"):
            self.assertEqual(audit.function_source(self.previous,name),
                             audit.function_source(self.new,name),
                             "unintended sequencer change "+name)
        for marker in ("b126_usb_service()","b124_drum_boot_mount()"):
            self.assertEqual(self.previous.count(marker),self.new.count(marker))

    def test_dim_layer_uses_the_NATIVE_Sloop_glow_not_blinking(self):
        s=self.new
        for literal in (
            "#define fm1_led_dim bb152_irq_dim",
            "static uint8_t fm1_led_dim[FM1_NCOL];",
            "static void bb152_stage_led_dim_key(uint32_t id,int on)",
            "bb152_irq_dim[i]=fm1_led_dim[i];",
            "fm1_input_tick();",
            "fm1_timer5_start(bb145_timer5_irq,5u);",
        ):
            self.assertIn(literal,s)
        self.assertEqual(s.count("bb152_irq_dim[i]=fm1_led_dim[i];"),1)
        self.assertIn("static void fm1_input_tick(void) BB147_FAST_FN;",s)
        self.assertEqual(s.count("#include \"fm1_input.h\""),1)
        # The Sloop driver at the pinned commit provides the 4us glow
        # layer and applies full brightness ahead of dim automatically.
        self.assertNotIn("PWM_PHASE",s)
        self.assertNotIn("for(i=0u;i<FM1_NCOL;i++)bb145_irq_led[i]=fm1_led[i];",s)

    def test_glow_tick_uses_direct_timer4_mmio_no_xip_long_jump(self):
        # B152 owner's Mac native link initially STOPped in .ram_text:
        # R_PI32V2_LONG_JUMP_23M2 against fm1_ticks. The pinned
        # fm1_time.h has static-inline (NOT always_inline) fm1_ticks(),
        # so -Os put its out-of-line helper in flash. An IRQ RAM scanner
        # must read that exact volatile TIMER4 CNT directly.
        src=self.new
        self.assertEqual(src.count("#define fm1_ticks() FM1_T4_CNT"),1)
        self.assertEqual(src.count("#undef fm1_ticks"),1)
        self.assertEqual(src.count('#include "fm1_time.h"'),1)
        self.assertLess(src.index('#include "fm1_time.h"'),
                        src.index("#define fm1_ticks() FM1_T4_CNT"))
        self.assertLess(src.index("#define fm1_ticks() FM1_T4_CNT"),
                        src.index('#include "fm1_input.h"'))
        self.assertLess(src.index('#include "fm1_input.h"'),
                        src.index("#undef fm1_ticks"))
        self.assertIn("static void fm1_input_tick(void) BB147_FAST_FN;",src)
        self.assertIn("fm1_input_tick();",src)
        self.assertEqual(self.previous.count("#define fm1_ticks() FM1_T4_CNT"),0)
        # The macro is temporarily scoped to the Sloop HAL, not the
        # foreground audio/timeline timebase in remaining app functions.
        self.assertIn("#undef fm1_ticks\nstatic volatile",src)

    def test_reject_non_pinned_timer4_accessor_header(self):
        bad=self.previous.replace('#include "fm1_time.h"',
                                  '#include "fm1_other_time.h"',1)
        with self.assertRaisesRegex(b.parent.Stop,
                                    "pinned TIMER4 register definition"):
            b.patch_led_driver(bad)

    def test_led_pub_is_atomic_for_both_full_and_dim(self):
        s=self.new
        start=s.index("static void bb145_led_publish(void)")
        end=s.index("\n#include \"fm1_adc.h\"",start)
        fn=s[start:end]
        self.assertIn('__asm__ volatile("cli"',fn)
        self.assertIn("bb145_irq_led[i]=fm1_led[i];",fn)
        self.assertIn("bb152_irq_dim[i]=fm1_led_dim[i];",fn)
        self.assertIn("csync",fn)
        self.assertLess(fn.index('volatile("cli"'),
                        fn.index("bb145_irq_led[i]"))
        self.assertLess(fn.index("bb152_irq_dim[i]"),
                        fn.index("csync"))

    def test_every_page_clears_glow_state_then_overlays_active_full(self):
        f=audit.function_source(self.new,"bb430_set_leds")
        self.assertIn("fm1_led_dim[p]=0u;",f)
        self.assertIn("fm1_led[p]=0u;",f)
        self.assertIn("if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u)",f)
        self.assertIn("fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ",f)
        self.assertIn("fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME)",f)
        self.assertIn("fm1_led_key(BB430_BTN_PLAY,bb430_seq_running",f)
        self.assertNotIn("if(avail&(1u<<k))fm1_led_key(k,1u)",f)

    def test_drums_have_dim_landmarks_one_selected_full(self):
        f=audit.function_source(self.new,"bb430_set_leds")
        self.assertIn("bb152_stage_led_dim_key(14u+k,1u);",f)
        self.assertIn("fm1_led_key(14u+k, (p==bb52_selected_pad) && !bb52_mute[p]);",f)
        self.assertIn("bb152_stage_led_dim_key(14u+k,1u);",f)
        self.assertIn("bb410_active_track<3u",f)
        self.assertIn("fm1_led_key(14u+24u+(uint32_t)bb410_active_track,1u);",f)

    def test_bass_seq_includes_real_operable_buttons_as_dim_landmarks(self):
        f=audit.function_source(self.new,"bb430_set_leds")
        case=f[f.index("case BB65_PAGE_BASS_SEQ:"):f.index("default:",f.index("case BB65_PAGE_BASS_SEQ:"))]
        for control in ("BB430_BTN_SEQ","BB430_BTN_REC","BB430_BTN_SEL",
                        "BB430_BTN_FX","BB440_BTN_ARP","BB440_BTN_GLO",
                        "BB40_BTN_OCT_DOWN","FM1_BTN_OCT_UP"):
            self.assertIn(control,case)

    def test_all_other_audio_waveform_transfer_functions_byte_exact(self):
        excluded={"bb52_render","bb430_set_leds"}
        for n in audit.PROTECTED:
            if n in excluded:continue
            if n in ("bb64_input_scan","normal_loop"):
                # These were changed by the proven Beta147 parent, not B152.
                pass
            self.assertEqual(audit.function_source(self.previous,n),
                             audit.function_source(self.new,n),
                             "unrelated firmware function modified "+n)

    def test_fail_closed_if_old_nav_gate_or_led_masks_move(self):
        with self.assertRaises(b.parent.Stop):
            b.patch_sequencer(self.previous.replace(
                "if(sy<168u && sy+BB903_STRIP_H>44u){",
                "if(sy<168u && sy+BB903_STRIP_H>42u){",1))
        with self.assertRaises(b.parent.Stop):
            b.patch_led_driver(self.previous.replace(
                "#define fm1_led bb145_irq_led",
                "#define fm1_led bb991_unknown_led",1))
        with self.assertRaises(b.parent.Stop):
            b.patch_page_leds(self.previous.replace(
                "for(k=0u;k<14u;k++)if(avail&(1u<<k))fm1_led_key(k,1u);",
                "for(k=0u;k<14u;k++){}",
                1))

    def test_content_addressed_review_no_hardware_or_flash_paths(self):
        p=b.output_folder(self.new)
        self.assertEqual(p.parent,b.DEST)
        self.assertTrue(p.name.startswith("source-"))
        self.assertEqual(len(p.name.removeprefix("source-")),64)
        s=(ROOT/"scripts/beta152_fm818_seq_led_dim_lab.py").read_text()
        for action in ("mido.open_output(","mido.open_input(",
                       "fl_erase(","usb_write(","ota_fwrite(","M-UPGRADE("):
            self.assertNotIn(action,s)
        self.assertIn('"flash_approved":False',s)
        self.assertIn('"physical_writes":False',s)


if __name__=="__main__":
    unittest.main()
