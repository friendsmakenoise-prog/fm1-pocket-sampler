"""B182 virtual FM821 0x05 1ms READ-only transport and verified archive tests.

Synthetic USB/MIDI messages, no connected hardware/firmware.
Preserve B181 ABC 2ms, B180 seven-file archive and B179 56-sector BBD1.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta182_fm821_drum_readonly as fast
import bboy_beta181_fm821_abc_readonly as b181
import bboy_beta180_fm821_speed_profile as b180
import bboy_beta179_fm821_readonly_backup as b179
import bboy_beta126_drum_wire as wire
import test_beta180_fm821_speed_profile as previous_tests

MIDO=previous_tests.MIDO
VirtualClock=previous_tests.VirtualClock
RX=previous_tests.WireRX
TX=previous_tests.WireTX
response=previous_tests.response

class B182DrumReadOnlyTests(unittest.TestCase):
    def setUp(self):
        self.clock=VirtualClock()
    def test_1ms_only_drum_inherits_B181_ABC_and_B180_archive(self):
        self.assertEqual(fast.POLL_SECONDS,.001)
        self.assertEqual(fast.ORIGINAL_DRUM_POLL_SECONDS,.002)
        self.assertEqual(b181.POLL_SECONDS,.002)
        self.assertEqual(b180.POLL_SECONDS,.002)
        self.assertEqual(fast.REPORT_FILE,b180.REPORT_FILE)
        self.assertEqual(fast.EXPECTED_REPLIES,14336)
        self.assertEqual((wire.CAPS,wire.READ,wire.ACK),(0x20,0x27,0x60))

    def test_1ms_wakeup_and_matching_verified_32byte_reply(self):
        nonce=7654
        original=bytes(range(32))
        def reply(packet):
            self.assertEqual(packet,wire.packet(wire.READ,nonce,slot=3,index=41))
            return (response(wire.READ,nonce,sector=3,index=41,data=original),)
        rx=RX(reply,delay_empty_polls=3)
        tx=TX(rx)
        c=fast.Counters(clock=self.clock.monotonic)
        data=fast.read_exchange(rx,tx,MIDO,wire.READ,nonce,sector=3,index=41,
                 metrics=c,monotonic=self.clock.monotonic,sleep=self.clock.sleep)
        self.assertEqual(data,original)
        self.assertEqual(self.clock.sleeps,[.001]*3)
        self.assertEqual(c.drums["replies"],1)
        self.assertEqual(c.drums["empty_polls"],3)
        self.assertEqual(c.report()["poll_interval_seconds"],.001)
        self.assertEqual(
           c.report()["b182_drum_0x05"]["requested_host_idle_sleep_s"],.003)

    def test_drum_read_opcodes_only_no_send_for_writer_caps_unchanged(self):
        class NoDevice:
            def send(self,*args):raise AssertionError("unsafe MIDI write sent")
        for op in (wire.BEGIN,wire.SELECT,wire.DATA,wire.SEAL,
                   wire.VERIFY,wire.ABORT,0x28):
            with self.subTest(op=op):
                with self.assertRaisesRegex(b179.Stop,"forbids"):
                    fast.read_exchange(None,NoDevice(),MIDO,op,345)
        for sector,index in [(56,0),(-1,0),(0,128),(0,-1)]:
            with self.subTest(sector=sector,index=index):
                with self.assertRaisesRegex(b179.Stop,"out of bounds"):
                    fast.read_exchange(None,NoDevice(),MIDO,wire.READ,345,
                                       sector=sector,index=index)
        with self.assertRaisesRegex(b179.Stop,"out of bounds"):
            fast.read_exchange(None,NoDevice(),MIDO,wire.CAPS,345,index=1)

    def test_wrong_nonce_and_index_are_ignored_even_if_wellformed(self):
        nonce=7011
        good=b"k"*32
        def replies(frame):
            return (
                response(wire.READ,nonce+1,sector=2,index=71,data=b"x"*32),
                response(wire.READ,nonce,sector=2,index=70,data=b"y"*32),
                response(wire.READ,nonce,sector=2,index=71,data=good))
        rx=RX(replies,delay_empty_polls=2)
        tx=TX(rx)
        data=fast.read_exchange(rx,tx,MIDO,wire.READ,nonce,
              sector=2,index=71,monotonic=self.clock.monotonic,
              sleep=self.clock.sleep)
        self.assertEqual(data,good)
        self.assertEqual(self.clock.sleeps,[.001,.001])

    def test_wrong_checksum_matching_ack_stops(self):
        nonce=2333
        good=response(wire.READ,nonce,sector=1,index=4,data=b"z"*32)
        raw=bytearray(good.data);raw[12]^=1
        rx=RX(lambda packet:(SimpleNamespace(type="sysex",data=bytes(raw)),))
        tx=TX(rx)
        with self.assertRaisesRegex(b179.Stop,"invalid CRC"):
            fast.read_exchange(rx,tx,MIDO,wire.READ,nonce,sector=1,index=4,
                  monotonic=self.clock.monotonic,sleep=self.clock.sleep)

    def test_wrong_session_timeout_two_attempts_not_unbounded(self):
        nonce=2333
        rx=RX(lambda packet:(
            response(wire.READ,nonce+1,data=b"z"*32),))
        tx=TX(rx)
        with self.assertRaisesRegex(b179.Stop,"READ ONLY drum timeout"):
            fast.read_exchange(rx,tx,MIDO,wire.READ,nonce,
                monotonic=self.clock.monotonic,sleep=self.clock.sleep)
        self.assertEqual(len(tx.sent),2)
        self.assertGreaterEqual(self.clock.t,8.)
        self.assertTrue(all(t==.001 for t in self.clock.sleeps))

    @classmethod
    def setUpClass(cls):
        previous_tests.B180PerfReviewTests.setUpClass()
        cls.old=previous_tests.B180PerfReviewTests()
        cls.raw=cls.old.raw
        cls.plain=cls.old.plain

    def test_all_56_sectors_twice_exact_original_14336_replies(self):
        nonce=1701
        raw=self.raw
        def replies(frame):
            sector,index=frame[7],frame[8]
            if frame[4]==wire.CAPS:
                return (response(wire.CAPS,nonce),)
            payload=raw[4096*sector+32*index:4096*sector+32*(index+1)]
            return (response(wire.READ,nonce,sector=sector,index=index,
                             data=payload),)
        rx=RX(replies)
        tx=TX(rx)
        c=fast.Counters(clock=self.clock.monotonic)
        self.assertEqual(fast.read_exchange(rx,tx,MIDO,wire.CAPS,nonce),b"")
        for _ in range(2):
            rebuilt=b"".join(fast.read_sector(rx,tx,MIDO,nonce,sector,c)
                             for sector in range(56))
            self.assertEqual(rebuilt,self.raw)
        self.assertEqual(c.drums["replies"],14336)
        self.assertEqual(c.drums["requested_bytes"],458752)
        self.assertEqual(c.drums["retries"],0)
        self.assertEqual(len(tx.sent),14337)
        report=c.report()
        self.assertEqual(report["b182_drum_0x05"]["read_replies"],14336)
        self.assertEqual(report["b182_drum_0x05"]["empty_polls"],0)
        self.assertTrue(report["b182_drum_0x05"]
                        ["original_56_sector_double_read_preserved"])

    def test_original_archive_and_B181_ABC_metrics_still_strictly_verified(self):
        c=fast.Counters()
        def samples(slot):
            for _ in range(2400):
                c.sample_ack(slot,SimpleNamespace(READ=0x27,READ_BEGIN=0x26,
                             READ_END=0x28),0x27,0,1,.005)
            wire_sample=SimpleNamespace(READ=0x27,READ_BEGIN=0x26,
                                        READ_END=0x28)
            c.sample_ack(slot,0x26,wire_sample,0,0,.003)
            c.sample_ack(slot,0x28,wire_sample,0,0,.003)
            return self.old.sample_reader(slot)
        def drum(sector):
            for _ in range(128):
                c.ack(attempt=0,empty_polls=2,elapsed=.006)
            return self.old.drum_reader(sector)
        with patch.object(b179.bass,"inspect_bank",
                          return_value={"dx7_voices":50,"bass_voices":10}):
            data=fast.capture_profiled(samples,self.old.dx7_reader,
                                       drum,counters=c)
            self.assertTrue(data["read_only_double_read_confirmed"])
            p=data["b180_profile"]
            self.assertEqual(p["b182_drum_0x05"]["read_replies"],14336)
            self.assertEqual(p["b181_sample_0x03"]["overall"]["read_replies"],
                             14400)
            self.assertEqual(p["poll_interval_seconds"],.001)
            with TemporaryDirectory() as tmp:
                saved=fast.save_snapshot(Path(tmp),"B182 Test",data)
                checked=fast.verify_snapshot(saved)
                self.assertEqual(checked["bank_manifest"]["device_identity"],
                                 "FM-1_821")
                self.assertEqual((saved/"drums.bbd1").read_bytes(),self.plain)
                self.assertEqual((saved/"drums_raw_encrypted.bin").read_bytes(),
                                 self.raw)
                self.assertTrue((saved/"b180_read_performance.json").is_file())
                self.assertFalse((saved/"b182_read_performance.json").exists())
                original=(saved/"fm821_sound_backup.json").read_bytes()
                self.assertNotIn(b"b182_drum_0x05",original)
                sidecar=saved/"b180_read_performance.json"
                text=sidecar.read_text()
                sidecar.write_text(text.replace(
                    '"poll_interval_seconds": 0.001',
                    '"poll_interval_seconds": 0.002',1))
                with self.assertRaisesRegex(b179.Stop,"B182 original full"):
                    fast.verify_snapshot(saved)

    def test_existing_writer_modules_and_firmware_not_changed(self):
        code=(ROOT/"companion/bboy_beta182_fm821_drum_readonly.py").read_text()
        self.assertIn("op in (wire.CAPS,wire.READ)",code)
        self.assertIn("previous.read_sample",code)
        self.assertIn("b179.dx7._read_bank",code)
        self.assertIn("previous.save_snapshot",code)
        self.assertIn("previous.verify_snapshot",code)
        for forbidden in ("fw.rewrap(","mflasher.","fl_erase(",
                          "ota_fwrite(","wire.DATA,nonce"):
            self.assertNotIn(forbidden,code)

if __name__=="__main__":
    unittest.main()
