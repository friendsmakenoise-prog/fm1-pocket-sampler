"""B141: isolated FM816 source-patch, C pixel-pack and review guard tests.

No actual device, firmware packaging or JieLi compiler needed for tests.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta141_fm816_narrow_home_review as n
import beta140_fm816_lcd_rectangle_model as geometry

FIXTURE = r'''
#define BB903_STRIP_H 16u
#define BB903_STRIPS 15u
static uint16_t bb903_strip[2][240u * BB903_STRIP_H];
static uint16_t bb903_dirty_mask;
static uint8_t bb903_prepared;
static uint8_t bb903_prepared_strip;
static uint8_t bb903_prepared_buf;
static uint8_t bb903_dma_buf,bb903_next_buf;
static uint32_t bb903_wave_col, bb903_wave_target_a, bb903_wave_target_b;
static uint16_t bb136_map_dirty(uint16_t x) {return x;}
static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= bb136_map_dirty(mask); }
static void fake_render_home(void)
{
  bb903_text(px,sy,8,10,"B-BOY // THE CRATE",BB_WHITE,1);
  bb903_text(px,sy,188,10,bb430_seq_running?"PLAY":"STOP",BB_GREEN,1);
}
static void bb430_seq_start(void)
{
  else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}
static void bb430_seq_stop(void)
{
  else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}
static void bb903_ui_service(uint32_t notes)
{
    if (bb903_prepared) {
        bit=1u<<bb903_prepared_strip;
        if ((bb903_dirty_mask&bit) &&
            !(bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)) {
            bb903_prepared=0u;
        } else {
            if (!bb903_lcd_ready()) return;
            lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);
            bb903_dma_buf=bb903_prepared_buf; bb903_prepared=0u; bb_audio_service(); return;
        }
    }
    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~bit);
    bb903_render_strip(strip,buf);
    bb903_prepared_strip=(uint8_t)strip; bb903_prepared_buf=(uint8_t)buf; bb903_prepared=1u;
}
static void bb903_ui_init(void)
{
    bb903_dma_buf=0u; bb903_next_buf=0u; bb903_wave_col=0u;
    bb903_wave_target_a=0xFFFFFFFFu; bb903_wave_target_b=0xFFFFFFFFu;
}
'''

def function_body(source,name):
    start=source.index("static void "+name+"(")
    brace=source.index("{",start)
    depth=0
    for end in range(brace,len(source)):
        if source[end]=="{":depth+=1
        if source[end]=="}":
            depth-=1
            if depth==0:return source[start:end+1]
    raise AssertionError("no function end")

class NativeNarrowReview(unittest.TestCase):
    def test_known_transport_source_patches_only_two_real_call_sites(self):
        output=n.patch_narrow(FIXTURE)
        self.assertEqual(output.count("bb141_home_transport_dirty();"),2)
        self.assertIn("bb141_full_physical((uint16_t)bit);",output)
        self.assertIn("bb141_pack_strip(buf,bb141_prepared_x,bb141_prepared_w);",output)
        self.assertIn("bb141_prepared_w,BB903_STRIP_H",output)
        self.assertNotIn("lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u",output)
        self.assertIn("bb141_left[k]=240u;bb141_right[k]=0u;",output)
        self.assertEqual(output.count("bb903_render_strip(strip,buf);"),1)
        self.assertIn("lcd_blit(bb141_prepared_x",output)

    def test_fail_closed_unexpected_ui_or_bus_or_source_anchor(self):
        for old,new in (
            ('"PLAY":"STOP"','"START":"END"'),
            ("#define BB903_STRIP_H 16u","#define BB903_STRIP_H 24u"),
            ("static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= bb136_map_dirty(mask); }",
             "static void bb903_mark(uint16_t mask) { bb903_dirty_mask ^= bb136_map_dirty(mask); }"),
            ("bb903_prepared=0u;\n        } else {",
             "bb903_prepared=1u;\n        } else {"),
            ("bb903_render_strip(strip,buf);","render_different_page(strip,buf);"),
        ):
            with self.subTest(old=old),self.assertRaises(n.parent.Stop):
                n.patch_narrow(FIXTURE.replace(old,new))
        with self.assertRaises(n.parent.Stop):
            n.patch_narrow(FIXTURE.replace("bb903_mark(BB431_SEQ_HEADER_MASK)",
                                             "bb903_mark(0xffffu)",1))

    def test_strip_packing_produces_exact_rectangle_rgb565_pixels(self):
        cc=shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not cc:self.skipTest("No host C compiler")
        source=n.patch_narrow(FIXTURE)
        pack=function_body(source,"bb141_pack_strip")
        c=r'''#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB903_STRIP_H 16u
#define BB903_STRIPS 15u
static uint16_t bb903_strip[2][240u * BB903_STRIP_H];
''' + pack + r'''
static void test_band(unsigned left,unsigned width,unsigned buffer)
{
    uint16_t original[240u * BB903_STRIP_H];
    for(unsigned row=0;row<BB903_STRIP_H;row++)
        for(unsigned col=0;col<240;col++)
            original[row*240u+col]=(uint16_t)((row<<8)|col);
    memcpy(bb903_strip[buffer],original,sizeof original);
    bb141_pack_strip(buffer,left,width);
    for(unsigned row=0;row<BB903_STRIP_H;row++)
        for(unsigned col=0;col<width;col++)
            assert(bb903_strip[buffer][row*width+col]==original[row*240u+left+col]);
}
int main(void)
{
    test_band(184u,56u,0u);
    test_band(0u,240u,0u);
    test_band(0u,1u,1u);
    test_band(239u,1u,1u);
    test_band(88u,72u,0u);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"pack.c";exe=Path(tmp)/"pack"
            src.write_text(c)
            built=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                                  str(src),"-o",str(exe)],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            executed=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(executed.returncode,0,executed.stderr)

    def test_only_small_home_label_is_narrow_all_other_marks_full(self):
        # x=188..211 and 7px glyph height at y=10..16. The chosen band
        # rectangle 184..239 covers both band 0 and band 1.
        bands=geometry.DirtyBands.empty()
        bands.mark_proven_rect(184,0,56,32)
        self.assertEqual(bands.rectangles(),[(184,0,56,16),(184,16,56,16)])
        narrow=bands.pixel_payload_bytes()
        self.assertEqual(narrow,3584)
        self.assertEqual(2*geometry.FULL_WIDTH_PAYLOAD,15360)
        bands.mark_full_width_mask(1<<0)
        self.assertEqual(bands.rectangles(),[(0,0,240,16),(184,16,56,16)])
        self.assertGreater(bands.pixel_payload_bytes(),narrow)
        # Coalesced full invalidation must win over narrow pending damage.
        bands.mark_full_width_mask(0x7fff)
        self.assertEqual(bands.pixel_payload_bytes(),15*7680)

    def test_prior_firmware_review_is_not_overwritten(self):
        self.assertNotEqual(n.OUT,n.parent.DEST)
        self.assertTrue(str(n.OUT).endswith("beta141_fm816_narrow_home_review"))
        src=(ROOT/"scripts/beta141_fm816_narrow_home_review.py").read_text()
        for forbidden in ("mido.open_output(","ota_fwrite(","nor_write(", ".fwsc"):
            self.assertNotIn(forbidden,src)
        self.assertIn("audit.verify_protected(source,candidate",src)
        self.assertIn("original.previous.stage_fm812_validator(",src)
        self.assertIn("PINNED_B138_NATIVE=",src)
        self.assertIn("parent.safe_write(cfile,candidate.encode())",src)

if __name__=="__main__":
    unittest.main()
