"""Beta140: offline bounds/dirty-queue tests; no FM816 firmware/device I/O."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta140_fm816_lcd_rectangle_model as model


class LCDRectangleModel(unittest.TestCase):
    def test_full_width_fallback_matches_beta138_strip_payload(self):
        state=model.DirtyBands.empty()
        state.mark_full_width_mask(0x7fff)
        self.assertEqual(len(state.rectangles()),15)
        self.assertEqual(state.pixel_payload_bytes(),115200)
        self.assertTrue(all(w==240 and h==16 for _,_,w,h in state.rectangles()))

    def test_narrow_caption_avoids_unnecessary_spi_pixel_payload(self):
        report=model.summarize_rectangles([(100,0,40,16)])
        self.assertEqual(report["rectangle_bytes"],1280)
        self.assertEqual(report["full_width_bytes_for_same_dirty_bands"],7680)
        self.assertEqual(report["bytes_avoided"],6400)
        self.assertTrue(report["only_pixel_payload"])
        self.assertTrue(report["no_firmware_changes"])

    def test_full_width_waveform_is_identical_transfer_volume(self):
        report=model.summarize_rectangles([(0,64,240,64)])
        self.assertEqual(report["dirty_band_count"],4)
        self.assertEqual(report["bytes_avoided"],0)

    def test_clipping_boundaries_and_coverage(self):
        state=model.DirtyBands.empty()
        state.mark_proven_rect(239,239,1,1)
        self.assertEqual(state.rectangles(),[(239,224,1,16)])
        state.mark_proven_rect(0,0,1,1)
        self.assertEqual(state.rectangles(),[(0,0,1,16),(239,224,1,16)])
        for x,y,w,h in (
            (0,0,0,1),(0,0,1,0),(-1,0,2,1),
            (239,239,2,1),(0,239,1,2),(240,0,1,1),
            (0,240,1,1),(0,0,241,16),(0,0,40,241),
            (0.5,0,1,1),(0,0,1,"2"),
        ):
            with self.subTest(rect=(x,y,w,h)),self.assertRaises(ValueError):
                state.mark_proven_rect(x,y,w,h)

    def test_rectangles_union_per_band_not_individual_fragment(self):
        state=model.DirtyBands.empty()
        state.mark_proven_rect(25,2,40,10)
        state.mark_proven_rect(45,9,40,14)
        self.assertEqual(state.rectangles(),[(25,0,60,16),(45,16,40,16)])
        self.assertEqual(state.pixel_payload_bytes(),2*(60+40)*16)

    def test_full_mask_wins_over_narrow_rectangle(self):
        state=model.DirtyBands.empty()
        state.mark_proven_rect(100,48,10,8)
        state.mark_full_width_mask(1<<3)
        self.assertEqual(state.rectangles(),[(0,48,240,16)])
        for bad_mask in (-1,1<<15,True,0.5):
            with self.subTest(bad_mask=bad_mask),self.assertRaises(ValueError):
                state.mark_full_width_mask(bad_mask)

    def test_take_dma_snapshot_leaves_new_invalidation_pending(self):
        state=model.DirtyBands.empty()
        state.mark_proven_rect(16,32,40,8)
        sent=state.take_band_for_dma(2)
        self.assertEqual(sent,(16,32,40,16))
        self.assertEqual(state.rectangles(),[])
        # This happens after submission while the old DMA borrows the buffer.
        state.mark_proven_rect(72,35,25,7)
        self.assertEqual(state.rectangles(),[(72,32,25,16)])
        self.assertEqual(state.take_band_for_dma(2),(72,32,25,16))
        self.assertIsNone(state.take_band_for_dma(2))
        # The foreground still owns neither DMA buffer until completion:
        # geometry model does not assert any LCD hardware ownership.
        for idx in (-1,15,3.2,False):
            with self.subTest(idx=idx),self.assertRaises(ValueError):
                state.take_band_for_dma(idx)

    def test_no_hardware_or_firmware_api(self):
        source=(ROOT/"scripts/beta140_fm816_lcd_rectangle_model.py").read_text()
        for forbidden in ("mido.open", "lcd_blit(", "flash_write(",
                          "ota_fwrite(", "stagebk9_factory_free", ".fwsc"):
            self.assertNotIn(forbidden,source)

if __name__=="__main__":
    unittest.main()
