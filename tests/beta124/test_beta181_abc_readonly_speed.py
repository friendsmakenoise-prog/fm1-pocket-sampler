"""B181 read-only 0x03 A/B/C performance and transport safety test suite.

No physical device; synthetic 32-byte SysEx ACKs only. Reuses B180 real
BBD1/BN25 validation and keeps the full B179 seven-file format.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta181_fm821_abc_readonly as fast
import bboy_beta180_fm821_speed_profile as b180
import bboy_beta179_fm821_readonly_backup as b179
import bboy_onecopy_wire as wire
import test_beta180_fm821_speed_profile as oldtests

MIDO=SimpleNamespace(
    Message=lambda kind,**kw:SimpleNamespace(type=kind,**kw))

def ack(op,slot,nonce,index=0,*,status=None,audio=b""):
    if status is None:
        status={wire.READ_BEGIN:wire.STATUSES["accepted"],
                wire.READ:wire.STATUSES["accepted"],
                wire.READ_END:wire.STATUSES["verified"]}[op]
    raw=bytearray(wire.PFX+bytes(
        (wire.ACK,op,nonce&127,nonce>>7,wire.SLOTS.index(slot),
         index&127,index>>7,status)))
    if op==wire.READ:
        assert len(audio)==32
        for b in audio:raw.extend((b>>4,b&15))
    raw.append(wire.crc7(raw))
    assert len(raw)==(77 if op==wire.READ else 13)
    return SimpleNamespace(type="sysex",data=bytes(raw))

class VirtualClock:
    def __init__(self):
        self.t=0.
        self.sleeps=[]
    def monotonic(self):return self.t
    def sleep(self,x):
        self.t+=x
        self.sleeps.append(x)

class RX:
    def __init__(self,replies,empty_before=0):
        self.replies=replies
        self.queue=[]
        self.empty_before=empty_before
        self.empty_left=0
    def iter_pending(self):
        if self.queue and self.empty_left:
            self.empty_left-=1
            return iter(())
        tmp=self.queue;self.queue=[]
        return iter(tmp)
    def deliver(self,raw):
        self.queue=list(self.replies(raw))
        self.empty_left=self.empty_before

class TX:
    def __init__(self,rx):
        self.rx=rx;self.sent=[]
    def send(self,message):
        if message.type!="sysex":raise AssertionError("not a SysEx")
        frame=bytes(message.data)
        self.sent.append(frame)
        self.rx.deliver(frame)

def read_responder(frame):
    op=frame[4];nonce=frame[5]|frame[6]<<7
    slot=wire.SLOTS[frame[7]]
    index=frame[8]|frame[9]<<7
    if op==wire.READ:
        sound=bytes((wire.SLOTS.index(slot)*31+index+i)&255 for i in range(32))
    else:sound=b""
    return (ack(op,slot,nonce,index,status=None,audio=sound),)

class B181ReadOnlyTests(unittest.TestCase):
    def test_source_geometry_and_unchanged_B180_drum_poll(self):
        self.assertEqual(fast.POLL_SECONDS,.002)
        self.assertEqual(fast.ORIGINAL_ABC_POLL_SECONDS,.006)
        self.assertEqual((fast.COUNT,fast.CHUNK,fast.EXPECTED_BYTES),
                         (2400,32,76800))
        self.assertEqual(b180.POLL_SECONDS,.002)
        self.assertEqual((wire.READ_BEGIN,wire.READ,wire.READ_END),
                         (0x26,0x27,0x28))

    def test_single_chunk_preserves_exact_32_bytes_and_op_nonce_slot_index(self):
        nonce=1001
        rx=RX(read_responder)
        tx=TX(rx)
        s,d=fast.exchange(rx,tx,MIDO,wire,"B",wire.READ,nonce,index=127)
        self.assertEqual(s,wire.STATUSES["accepted"])
        self.assertEqual(d,bytes((31+127+i)&255 for i in range(32)))
        self.assertEqual(tx.sent,[wire.packet(wire.READ,"B",nonce,index=127)])

    def test_2ms_sleep_and_stale_wrong_session_ignored(self):
        nonce=1001
        def replies(frame):
            return (ack(wire.READ,"C",nonce+1,index=10,audio=b"x"*32),
                    ack(wire.READ,"C",nonce,index=9,audio=b"y"*32),
                    ack(wire.READ,"C",nonce,index=10,audio=b"z"*32))
        rx=RX(replies,empty_before=2)
        tx=TX(rx)
        clock=VirtualClock()
        c=fast.Counters(clock=clock.monotonic)
        s,d=fast.exchange(rx,tx,MIDO,wire,"C",wire.READ,nonce,index=10,
                          metrics=c,monotonic=clock.monotonic,
                          sleep=clock.sleep)
        self.assertEqual(d,b"z"*32)
        self.assertEqual(clock.sleeps,[.002,.002])
        self.assertEqual(c.sample["C"]["read_replies"],1)
        self.assertEqual(c.sample["C"]["empty_polls"],2)
        self.assertEqual(c.sample["C"]["retries"],0)

    def test_read_only_allowlist_forbids_all_write_commands(self):
        class NoDevice:
            def send(self,*a):raise AssertionError("unsafe device command")
        for op in (wire.CAPS,wire.BEGIN,wire.DATA,wire.VERIFY,
                   wire.COMMIT,wire.ABORT,0x29,0x2a):
            with self.subTest(op=op):
                with self.assertRaisesRegex(b179.Stop,"forbids"):
                    fast.exchange(None,NoDevice(),MIDO,wire,"A",op,43)
        for invalid in (("D",wire.READ,0),("A",wire.READ,2400),
                        ("B",wire.READ_END,1)):
            with self.assertRaises(b179.Stop):
                fast.exchange(None,NoDevice(),MIDO,wire,invalid[0],
                              invalid[1],43,index=invalid[2])

    def test_matching_corrupt_ack_always_stops_not_stale(self):
        good=ack(wire.READ,"A",55,3,audio=b"v"*32)
        bad=bytearray(good.data)
        bad[12]^=1  # changes audio but leaves checksum INVALID
        rx=RX(lambda frame:(SimpleNamespace(type="sysex",data=bytes(bad)),))
        tx=TX(rx)
        clk=VirtualClock()
        with self.assertRaisesRegex(b179.Stop,"malformed"):
            fast.exchange(rx,tx,MIDO,wire,"A",wire.READ,55,index=3,
                          monotonic=clk.monotonic,sleep=clk.sleep)

    def test_wrong_session_only_timeout_with_bounded_retries(self):
        rx=RX(lambda f:(ack(wire.READ,"A",777,4,audio=b"x"*32),))
        tx=TX(rx);clk=VirtualClock()
        with self.assertRaisesRegex(b179.Stop,"timeout"):
            fast.exchange(rx,tx,MIDO,wire,"A",wire.READ,776,index=4,
                          monotonic=clk.monotonic,sleep=clk.sleep)
        self.assertEqual(len(tx.sent),2)
        self.assertGreaterEqual(clk.t,6.)
        self.assertTrue(all(x==.002 for x in clk.sleeps))

    def test_missing_sample_refuses_full_backup_and_no_device_writer(self):
        rx=RX(lambda f:(ack(wire.READ_BEGIN,"A",f[5]|f[6]<<7,
                            status=wire.STATUSES["missing"]),))
        tx=TX(rx)
        self.assertIsNone(fast.read_sample(rx,tx,MIDO,wire,"A"))
        self.assertEqual([p[4] for p in tx.sent],[wire.READ_BEGIN])

    def test_entire_slot_2400_read_plus_verify_twice(self):
        rx=RX(read_responder)
        tx=TX(rx)
        c=fast.Counters()
        one=fast.read_sample(rx,tx,MIDO,wire,"A",c)
        two=fast.read_sample(rx,tx,MIDO,wire,"A",c)
        self.assertEqual(one,two)
        self.assertEqual(len(one),76800)
        self.assertEqual([p[4] for p in tx.sent].count(wire.READ),4800)
        self.assertEqual([p[4] for p in tx.sent].count(wire.READ_BEGIN),2)
        self.assertEqual([p[4] for p in tx.sent].count(wire.READ_END),2)
        self.assertEqual(c.sample["A"]["read_replies"],4800)
        self.assertEqual(c.sample["A"]["begin_replies"],2)
        self.assertEqual(c.sample["A"]["end_replies"],2)
        self.assertEqual(c.sample["A"]["retries"],0)

    def test_full_verified_ABC_drums_DX_archive_and_B180_profile_compat(self):
        oldtests.B180PerfReviewTests.setUpClass()
        one=oldtests.B180PerfReviewTests()
        c=fast.Counters()
        def fake_sample(slot):
            # Transport checked in dedicated 2400×2 test; fill accounting
            # here to exercise the 7-bank archival compatibility side.
            for _ in range(fast.COUNT):
                c.sample_ack(slot,wire.READ,wire,0,1,.005)
            c.sample_ack(slot,wire.READ_BEGIN,wire,0,0,.003)
            c.sample_ack(slot,wire.READ_END,wire,0,0,.003)
            return one.sample_reader(slot)
        with patch.object(b179.bass,"inspect_bank",
                          return_value={"dx7_voices":50,"bass_voices":10}):
            data=fast.capture_profiled(fake_sample,one.dx7_reader,
                                       one.drum_reader,counters=c)
            self.assertTrue(data["read_only_double_read_confirmed"])
            for slot in "ABC":
                self.assertEqual(data["b180_profile"]["b181_sample_0x03"]
                                 ["sample_A_B_C"][slot]["read_replies"],4800)
            with TemporaryDirectory() as d:
                folder=fast.save_snapshot(Path(d),"B181",data)
                verified=fast.verify_snapshot(folder)
                self.assertEqual(verified["bank_manifest"]["device_identity"],
                                 "FM-1_821")
                self.assertEqual((folder/"drums.bbd1").read_bytes(),one.plain)
                self.assertTrue((folder/"b180_read_performance.json").is_file())
                self.assertFalse((folder/"b181_read_performance.json").exists())
                self.assertEqual(
                    verified["performance"]["b181_sample_0x03"]["overall"]
                    ["read_replies"],14400)
                self.assertEqual(
                    verified["performance"]["drum_0x05_ack_stats"]["replies"],0)
                target=folder/"b180_read_performance.json"
                raw=target.read_text()
                target.write_text(raw.replace(
                    '"read_replies": 4800','"read_replies": 4799',1))
                with self.assertRaisesRegex(b179.Stop,"incomplete sample"):
                    fast.verify_snapshot(folder)

    def test_no_writers_or_firmware_changed_by_new_client(self):
        code=(ROOT/"companion/bboy_beta181_fm821_abc_readonly.py").read_text()
        self.assertIn("op in (wire.READ_BEGIN,wire.READ,wire.READ_END)",code)
        self.assertIn("base.dx7._read_bank",code)
        self.assertIn("previous._read_sector",code)
        self.assertIn("previous.save_snapshot",code)
        self.assertNotIn("wire.COMMIT,nonce",code)
        self.assertNotIn("wire.DATA,nonce",code)
        self.assertNotIn("fw.rewrap(",code)
        self.assertNotIn("mflasher.",code)

if __name__=="__main__":
    unittest.main()
