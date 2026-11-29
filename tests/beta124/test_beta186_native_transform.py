"""B186 exact reversible additive source injection."""
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta186_fm821_packed_all_banks_native_review as build
class Transform(unittest.TestCase):
    def test_insertion_after_all_bank_definitions(self):
        for anchors in (build.ANCHORS,tuple(reversed(build.ANCHORS))):
            source="\n".join(anchors)+"\n"+build.DISPATCH+" 0;\n"
            candidate=build.transform(source)
            self.assertEqual(build.reverse(candidate,source),source)
            self.assertIn(anchors[-1]+build.EXTRA,candidate)
            self.assertIn(build.NEW_DISPATCH,candidate)
            self.assertEqual(candidate.replace(build.EXTRA,"").replace(build.NEW_DISPATCH,build.DISPATCH),source)
            with self.assertRaises(Exception):build.transform(candidate)
    def test_missing_anchor_rejected(self):
        with self.assertRaises(Exception):build.transform(build.DISPATCH)
if __name__=="__main__":unittest.main()
