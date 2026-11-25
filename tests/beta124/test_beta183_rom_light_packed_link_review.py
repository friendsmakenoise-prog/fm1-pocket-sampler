"""Native source integration guards; no real device/link during CI."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta183_fm821_rom_light_packed_link_review as review

class PackedLinkReviewTests(unittest.TestCase):
    def test_reversible_exact_delta(self):
        original="prefix\n"+review.INCLUDE+"\nbody\n"+review.DISPATCH+"\nsuffix"
        candidate=review.transform(original)
        self.assertEqual(review.reverse(candidate,original),original)
        self.assertIn(review.NEW_DISPATCH,candidate)
        with self.assertRaises(Exception):review.reverse(candidate+"x",original)

    def test_missing_or_duplicate_anchors_stop(self):
        for source in ("",review.INCLUDE,review.INCLUDE*2+review.DISPATCH,
                       review.INCLUDE+review.DISPATCH*2):
            with self.assertRaises(Exception):review.transform(source)

    def test_adapter_keeps_original_read_path(self):
        s=(ROOT/"hardware/ac791n/project/beta183_rom_light_packed_link_review.inc").read_text()
        for anchor in ("#ifndef B183_PACKED_LINK_REVIEW_ONLY","b126_flash_read(",
                       "b170_idle()","ota_wire_send(","b183_review_tx_failed",
                       "out[B183_PACK_FRAME]","frame[3]!=0x07u"):
            self.assertIn(anchor,s)
        for forbidden in ("b126_flash_erase(","b126_flash_program(","malloc(",
                          "B183_NATIVE_TX_271_AUDITED"):
            self.assertNotIn(forbidden,s)

if __name__=="__main__":unittest.main()
