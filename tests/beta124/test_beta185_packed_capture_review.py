"""End-to-end original complete capture using virtual packed drum replies."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta185_packed_capture_review as review
import bboy_beta183_packed128_wire as wire
import bboy_beta183_drum_bulk_wire as legacy
import test_beta183_bulk_protocol as virtual
import test_beta180_fm821_speed_profile as assets
from test_beta137_future_project_backup import valid_record
import bboy_beta183_complete_capture as capture
import bboy_beta183_complete_project as full

class FullCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):assets.B180PerfReviewTests.setUpClass()
    def test_complete_project_from_packed_capture(self):
        f=assets.B180PerfReviewTests();calls=[]
        def response(req):
            op=req[4];nonce=req[5]|req[6]<<7
            sector=req[7];index=req[8]|req[9]<<7
            offset=sector*4096+index*128
            raw=f.raw[offset:offset+128] if op==wire.READ else b""
            return [SimpleNamespace(type="sysex",data=wire.encode_reply(op,nonce,sector,index,raw))]
        rx=virtual.Rx(response);tx=virtual.Tx(rx)
        def sample(slot):calls.append(slot);return f.sample_reader(slot)
        def dx():calls.append("dx");return f.dx7_reader()
        rec,bank=valid_record()
        results=[]
        def read_sounds(*args):
            data=review.capture_review(rx,tx,virtual.MIDO,sample,dx)
            results.append(data)
            return data
        with TemporaryDirectory() as td, patch.object(review.original.bass,"inspect_bank",
                    return_value={"dx7_voices":50,"bass_voices":10}):
            dst=Path(td)/"complete.bboyproj"
            meta=capture.capture(dst,"in","out",read_song=lambda *a:(rec,bank),
                    read_sounds=read_sounds,identity=lambda *a:"FM-1_821")
            self.assertEqual(full.verify(dst),meta)
            self.assertEqual(results[0]["drum_raw"],f.raw)
            self.assertEqual(results[0]["drums"],f.plain)
            self.assertEqual(results[0]["packed_capture_review"]["drum_read_acks"],3584)
            self.assertEqual(calls,["A","A","B","B","C","C","dx","dx"])
            self.assertEqual(len(tx.sent),3585)
            self.assertEqual(tx.sent[0][4],wire.CAPS)
            self.assertTrue(all(p[4]==wire.READ for p in tx.sent[1:]))
    def test_caps_refusal_before_any_old_bank_reads(self):
        def response(req):
            nonce=req[5]|req[6]<<7
            return [SimpleNamespace(type="sysex",data=wire.encode_reply(wire.CAPS,nonce,status=legacy.LOCKED))]
        rx=virtual.Rx(response);tx=virtual.Tx(rx)
        def forbidden(*a):raise AssertionError("must not read any bank after refused CAPS")
        with self.assertRaises(RuntimeError):review.capture_review(rx,tx,virtual.MIDO,forbidden,forbidden)
        self.assertEqual(len(tx.sent),1)
if __name__=="__main__":unittest.main()
