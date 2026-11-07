"""Host-only FM815 review builder guards; no JieLi compilation/device calls."""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta125_fm815_readonly_neutral_bridge as fm815
import beta124_fm813_readonly_drum_bridge as fm813
import bboy_beta124_drum_bank as drums

class FM815SourceReview(unittest.TestCase):
    def test_reader_exactly_present_and_still_readonly(self):
        value=fm815.verify_reader_source(ROOT)
        self.assertEqual(len(value),64)
        self.assertEqual(fm815.VERSION,"FM-1_815")
        self.assertEqual(fm815.START,0x5a000)
        self.assertEqual(fm815.BANK_END,0x92000)
        self.assertEqual(fm815.APP,0x4120)
        self.assertFalse(fm815.OUTPUT.is_absolute())

    def test_two_identical_length_id_edits_only(self):
        # Small synthetic native prefix + full original app geometry.
        bank=drums.image_from_kit(drums.Kit([
            bytes([i+1])*drums.ORIGINAL_LENGTHS[i] for i in range(16)]))
        program=b"\x04\x81\x80\x00"+b"FM-1_813"+b"ABCD"*10+b"FM-1_813"
        native_len=16384
        app=program+b"\x11"*(native_len-len(program))
        app+=b"\xff"*(fm815.START-fm815.APP-len(app))
        app+=bank
        app+=b"\xff"*(fm815.END-fm815.BANK_END)
        self.assertEqual(len(app),fm815.END-fm815.APP)
        changed=fm815.rename_linked_app_only(app,native_len)
        self.assertEqual(changed[:native_len].count(b"FM-1_815"),2)
        self.assertEqual(changed.count(b"FM-1_813"),0)
        self.assertEqual(sum(a!=b for a,b in zip(app,changed)),2)
        self.assertEqual(changed[fm815.START-fm815.APP:fm815.BANK_END-fm815.APP],bank)
        self.assertEqual(changed[native_len:],app[native_len:])

    def test_identity_mutations_are_strictly_fail_closed(self):
        linked_len=16384
        src=b"FM-1_813"+b"z"*(linked_len-8)
        app=src+b"\xff"*(fm815.END-fm815.APP-linked_len)
        with self.assertRaisesRegex(fm815.Stop,"old native identities"):
            fm815.rename_linked_app_only(app,linked_len)
        with self.assertRaisesRegex(fm815.Stop,"native linked program length"):
            fm815.rename_linked_app_only(app,fm813.MAX_LINKED+4)
        with self.assertRaisesRegex(fm815.Stop,"wrong app.bin"):
            fm815.rename_linked_app_only(app[:100],linked_len)

if __name__=="__main__":
    unittest.main()
