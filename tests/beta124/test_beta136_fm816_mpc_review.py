"""Host-only regression gates for FM816 MPC UI and reduced double RGB565 strips.

No firmware linking or physical device operations occur in these tests.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),
               str(ROOT/"companion")]
import beta136_fm816_mpc_review as b

HOME = """static void bb430_render_home(uint16_t *px,uint32_t sy)
{
    bb430_box(px,sy,6,34,72,82,BB430_DARK,BB40_ORANGE);
    bb430_box(px,sy,84,34,72,82,BB430_DARK,BB40_PINK);
    bb430_box(px,sy,162,34,72,82,BB430_DARK,BB_GREEN);
    bb430_box(px,sy,6,124,110,82,BB430_DARK,BB430_GOLD);
    bb430_box(px,sy,124,124,110,82,BB430_DARK,BB430_BLUE);
    bb903_text(px,sy,8,228,bb71_status==9u?"LOAD FAILED":"RAM SAVE / LOAD",BB_DIM,1);
    /* same three-bar battery indicator stays in the lower-right footer */
    bb903_rect(px,sy,196,212,30,1,BB_DIM);
    if(!bb64_batt_valid)bb903_text(px,sy,201,214,"--",BB_WHITE,1);
    else for(uint32_t bi=0u;bi<3u;bi++)
        bb903_rect(px,sy,199+(int32_t)bi*9,215,6,6,
                   bi<bb64_batt_bars?BB_GREEN:BB430_DARK);
}

static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,0,0,"128 FM",BB_CYAN,1);
}
"""
FIXTURE = """#define BB903_STRIP_H 24u
#define BB903_STRIPS 10u
#define BB903_FULL_MASK 0x03FFu
#define BB903_WAVE_MASK 0x003Cu
#define BB903_STATUS_MASK 0x0200u
#define BB903_WAVE_CHUNK 8u
#define BB40_PINK 0xF81Fu
#define BB430_BLUE 0x3D1Du
#define BB430_GOLD 0xFD04u
#define BB_CYAN   0x07FFu
static uint16_t bb903_strip[2][240u * BB903_STRIP_H];
static const char BB903_DOUBLE_MARKER[]="DOUBLE 240X24 RGB565";
static uint16_t bb903_dirty_mask;
static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= mask; }
static void bb903_mark_full(void) { bb903_mark(BB903_FULL_MASK); }
static void bb903_mark_wave_status(void) { bb903_mark(BB903_WAVE_MASK | BB903_STATUS_MASK); }
static uint16_t bb431_seq_dirty_mask;
static void dummy(void) {
    if (bb903_dirty_mask&BB903_STATUS_MASK) {}
    if (bb903_prepared_strip==9u) {}
    if (bb903_dirty_mask&BB903_WAVE_MASK) {
        wave_hold=(uint16_t)(bb903_dirty_mask&BB903_WAVE_MASK);
        bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~BB903_WAVE_MASK);
    }
    lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);
}
static void bb903_render_strip(uint32_t strip, uint32_t buf) {}
static void bb49_render_perf(uint16_t *px,uint32_t sy)
{
    if(sy==9u*BB903_STRIP_H){ /* Last strip contains FMUS/VPEK. */ }
}
static void bb430_home_controls(void) {}
static void bb430_render_seq(uint16_t *px,uint32_t sy) {}
static int bb903_wave_cache_step(void) {return 1;}
""" + HOME + "\nstatic void b126_usb_service(void) {}\n" + """
static void bb430_seq_start(void) { bb52_hits[0]=1; }
static void bb40_draw_waveform(void) { bb40_wave_peak[0]=1; }
static void b124_drum_boot_mount(void) {}
static void fake_dispatch(void) { b126_usb_service(); b124_drum_boot_mount(); }
"""

class MPCHostReview(unittest.TestCase):
    def test_old_dirty_region_remap_covers_every_original_pixel(self):
        self.assertEqual(b.dirty_mask_for_geometry(0x03ff),0x7fff)
        self.assertEqual(b.dirty_mask_for_geometry(0x003c),0x01f8)
        self.assertEqual(b.dirty_mask_for_geometry(0x0200),0x6000)
        for old_index in range(10):
            expected=b.dirty_mask_for_geometry(1<<old_index)
            for pixel_y in range(24*old_index,24*(old_index+1)):
                self.assertTrue(expected & (1<<(pixel_y//16)),
                                (old_index,pixel_y))
            self.assertEqual(expected.bit_count(),2)
        with self.assertRaises(b.Stop):
            b.dirty_mask_for_geometry(1<<10)
        with self.assertRaises(b.Stop):
            b.dirty_mask_for_geometry(-1)

    def test_theme_is_list_only_and_preserves_save_load_battery_and_audio_tokens(self):
        changed=b.theme_source(FIXTURE)
        self.assertIn("B136: low-ink MPC-style Home",changed)
        self.assertIn('"DRUM KIT"',changed)
        self.assertIn("bb71_status==9u",changed)
        self.assertIn("bb64_batt_bars",changed)
        self.assertNotIn("bb430_box(px,sy,6,34",changed)
        self.assertEqual(changed.count("static void bb430_render_home"),1)
        self.assertIn("bb430_seq_start",changed)
        self.assertIn("bb40_draw_waveform",changed)
        self.assertIn("b124_drum_boot_mount",changed)
        self.assertIn("b126_usb_service",changed)
        self.assertIn("bb903_wave_cache_step(void)",changed)
        self.assertIn("#define BB_CYAN   0xC618u",changed)
        # Orange selection, yellow waveform end, red record and green PLAY
        # remain untouched by the transform.
        self.assertNotIn("#define BB903_STRIP_H 16u",changed)
        self.assertIn("bb430_seq_running?BB_GREEN:BB_DIM",changed)
        with self.assertRaises(b.Stop):
            b.theme_source(FIXTURE.replace("bb64_batt_bars","batt_missing"))

    def test_strip_keeps_double_buffer_and_translates_all_direct_checks(self):
        changed=b.strip_source(FIXTURE)
        self.assertIn("#define BB903_STRIP_H 16u",changed)
        self.assertIn("#define BB903_STRIPS 15u",changed)
        self.assertIn("bb903_strip[2][240u * BB903_STRIP_H]",changed)
        self.assertIn("bb136_map_dirty(mask)",changed)
        self.assertIn("BB136_WAVE_PHYSICAL_MASK",changed)
        self.assertIn("BB136_STATUS_PHYSICAL_MASK",changed)
        self.assertIn("bb903_prepared_strip>=13u",changed)
        self.assertIn("if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",changed)
        self.assertNotIn("if(sy==9u*BB903_STRIP_H){",changed)
        # Peak diagnostic at y220 spans both rows 208-223 and 224-239,
        # and must not be acknowledged until the last strip is rendered.
        last_strip=240//16-1
        self.assertEqual(last_strip,14)
        self.assertEqual(220//16,13)
        self.assertEqual((220+7-1)//16,14)
        self.assertIn("lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H",changed)
        self.assertNotIn("bb903_dirty_mask&BB903_WAVE_MASK",changed)
        self.assertNotIn("bb903_dirty_mask&BB903_STATUS_MASK",changed)
        self.assertIn("bb430_box(px,sy,6,34",changed)
        self.assertIn("b124_drum_boot_mount",changed)
        self.assertIn("bb430_seq_start",changed)
        self.assertIn("bb40_draw_waveform",changed)
        with self.assertRaisesRegex(b.Stop,"missing"):
            b.strip_source(FIXTURE.replace("bb903_prepared_strip==9u",
                                           "bb903_prepared_strip==7u"))

    def test_pinned_nested_c_block_is_recognised_without_relaxing_safety(self):
        # Generated ancestor FM793 and derivative source may retain {{ ... }}
        # for the exact original dirty-mask dispatcher.
        nested = FIXTURE.replace(
            "static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= mask; }",
            "static void bb903_mark(uint16_t mask) {{ bb903_dirty_mask |= mask; }}"
        )
        changed = b.strip_source(nested)
        self.assertIn("bb136_map_dirty(mask)", changed)
        self.assertIn("#define BB903_STRIPS 15u", changed)
        with self.assertRaisesRegex(b.Stop, "anchor"):
            b.strip_source(nested.replace("bb903_dirty_mask |= mask;",
                                          "bb903_dirty_mask ^= mask;"))

    def test_combined_is_both_and_rejects_unexpected_anchor_drift(self):
        final=b.variant_source(FIXTURE,"combined")
        self.assertIn("B136: low-ink MPC-style Home",final)
        self.assertIn("DOUBLE 240X16 RGB565",final)
        self.assertIn("bb136_map_dirty",final)
        self.assertIn("bb903_wave_cache_step",final)
        self.assertIn("if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",final)
        self.assertIn("b126_usb_service",final)
        self.assertEqual(final.count("static void bb430_render_home"),1)
        with self.assertRaises(b.Stop):
            b.variant_source(FIXTURE,"unexpected")
        with self.assertRaises(b.Stop):
            b.theme_source(FIXTURE.replace("bb430_box(px,sy,84,34",
                                           "bb430_tile(px,sy,84,34"))

    def test_review_files_cannot_overwrite_or_follow_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            dest=folder/"only_review.txt"
            b.safe_write(dest,b"review")
            b.safe_write(dest,b"review")
            with self.assertRaisesRegex(b.Stop,"refusing to overwrite"):
                b.safe_write(dest,b"new bytes")
            other=folder/"other"
            other.write_bytes(b"content")
            alias=folder/"symbolic"
            alias.symlink_to(other)
            with self.assertRaisesRegex(b.Stop,"unsafe output"):
                b.safe_write(alias,b"content")

    def test_link_stages_authenticated_validator_per_variant_before_compiling(self):
        import beta126_fm816_drum_writer as original
        import stagebk9_factory_free as linker
        baseline={
            "native_sha256":"a"*64,
            "native_app_bytes":345424, "ram_remaining":3504,
            "DX7_Bass_validator_sha256":"approved-digest"
        }
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(original.previous,"stage_fm812_validator",
                              return_value="WRONG") as staged,\
                 patch.object(linker,"actual_link") as linker_call:
                with self.assertRaisesRegex(b.Stop,"validator differs"):
                    b.build_variant(root,FIXTURE,"theme",baseline,link=True)
                staged.assert_called_once()
                linker_call.assert_not_called()
            # The same isolated directory, still no native linker/USB.
            with patch.object(original.previous,"stage_fm812_validator",
                              return_value="approved-digest") as staged,\
                 patch.object(linker,"actual_link",
                              side_effect=RuntimeError("MOCK LINK STOP")) as linker_call:
                with self.assertRaisesRegex(RuntimeError,"MOCK LINK STOP"):
                    b.build_variant(root,FIXTURE,"theme",baseline,link=True)
                staged.assert_called_once()
                linker_call.assert_called_once()

    def test_native_baseline_requires_same_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/b.BASE_SOURCE
            src.write_bytes(FIXTURE.encode())
            elf=root/b.BASE_ELF
            elf.write_bytes(b"\x7fELFdummy")
            native=root/b.BASE_NATIVE
            raw=bytes.fromhex("04818000")+b"A"*200
            native.write_bytes(raw)
            report=root/b.BASE_REPORT
            meta={
                "firmware_identity":"FM-1_816",
                "status":"MAC JIELI LINK PASS; WRITER REVIEW ONLY",
                "flash_approved":False,"device_access":False,
                "native_app_bytes":len(raw),
                "native_sha256":hashlib.sha256(raw).hexdigest(),
                "source_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),
                "ram_remaining":3504,"firmware_app_gap_bytes":6544,
            }
            report.write_text(json.dumps(meta))
            # Our normal fixture contains the required source service strings.
            got,source=b.validated_baseline(root)
            self.assertEqual(got,meta)
            self.assertEqual(source,FIXTURE)
            report.write_text(json.dumps(dict(meta,source_sha256="0"*64)))
            with self.assertRaisesRegex(b.Stop,"SHA256"):
                b.validated_baseline(root)
            report.write_text(json.dumps(dict(meta,flash_approved=True)))
            with self.assertRaises(Exception):
                b.validated_baseline(root)

if __name__=="__main__":
    unittest.main()
