"""B183 portable C + Python bulk 0x07 128B read-only protocol tests.

No MIDI devices, FWSC, bootloader operations or physical writes. Native
C core compiled for HOST TEST only, not Jieli app nor firmware package.
"""
from __future__ import annotations
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta183_drum_bulk_wire as wire
import bboy_beta183_drum_bulk_read as reader
import bboy_beta179_fm821_readonly_backup as b179
import test_beta180_fm821_speed_profile as prev

class Clock:
    def __init__(self):self.t=0.;self.sleeps=[]
    def monotonic(self):return self.t
    def sleep(self,x):self.t+=x;self.sleeps.append(x)

MIDO=SimpleNamespace(
    Message=lambda kind,**kw:SimpleNamespace(type=kind,**kw))

class Rx:
    def __init__(self,reply,empty=0):
        self.reply=reply;self.queue=[];self.empty=empty;self.remaining=0
    def iter_pending(self):
        if self.queue and self.remaining:
            self.remaining-=1
            return iter(())
        q=self.queue;self.queue=[]
        return iter(q)
    def submit(self,req):
        self.queue=list(self.reply(req))
        self.remaining=self.empty

class Tx:
    def __init__(self,rx):
        self.rx=rx;self.sent=[]
    def send(self,msg):
        if msg.type!="sysex":raise AssertionError("not SysEx")
        packet=bytes(msg.data)
        self.sent.append(packet)
        self.rx.submit(packet)

class B183FirmwareSideTests(unittest.TestCase):
    def test_new_namespace_geometry_and_zero_writer_commands(self):
        self.assertEqual(wire.PREFIX,b"\x7d\x42\x42\x07")
        self.assertNotEqual(wire.PREFIX,b179.drum_wire.PFX)
        self.assertNotEqual(wire.PREFIX,b"\x7d\x42\x42\x06")
        self.assertEqual(wire.PREFIX,b"\x7d\x42\x42\x07")
        self.assertEqual(wire.REQ,12)
        self.assertEqual(wire.BLOCK,128)
        self.assertEqual(wire.READ_RESP,269)
        self.assertEqual(wire.BANK_BYTES,229376)
        self.assertEqual(reader.READS,3584)
        self.assertEqual(reader.RAW_BYTES*2,458752)
        self.assertEqual(
            set((wire.CAPS,wire.READ128)),set((0x20,0x27)))

    def test_only_new_read_only_caps_and_128B_commands_allowed(self):
        for opcode in (0x21,0x22,0x23,0x24,0x25,0x26,0x28,
                       0x29,0x30,0x7f):
            with self.subTest(opcode=opcode):
                with self.assertRaisesRegex(wire.BulkWireError,"read-only"):
                    wire.packet(opcode,123)
        for kwargs in ({"sector":56},{"sector":-1},
                       {"index":32},{"index":-1}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(wire.BulkWireError):
                    wire.packet(wire.READ128,123,**kwargs)

    def test_128B_wire_round_trip_checksum_and_old_ack_never_matches(self):
        nonce=1001
        raw=bytes((n*3+9)&255 for n in range(128))
        request=wire.packet(wire.READ128,nonce,sector=55,index=31)
        self.assertEqual(len(request),12)
        self.assertEqual(sum(request)&127,127)
        answer=wire.encode_reply(wire.READ128,nonce,55,31,raw)
        self.assertEqual(len(answer),269)
        self.assertEqual(sum(answer)&127,127)
        self.assertEqual(wire.parse_reply(answer,op=wire.READ128,
                         nonce=nonce,sector=55,index=31),raw)
        self.assertFalse(wire.belongs_to_session(
            b179.drum_wire.PFX+b"\x60"+b"\x00"*30,op=wire.READ128,
            nonce=nonce,sector=55,index=31))
        bad=bytearray(answer)
        bad[18]^=1
        with self.assertRaisesRegex(wire.BulkWireError,"checksum"):
            wire.parse_reply(bad,op=wire.READ128,nonce=nonce,
                             sector=55,index=31)

    def test_caps_required_and_matching_stale_responses_are_ignored(self):
        clk=Clock()
        nonce=3211
        raw=b"\x91"*128
        def reply(frame):
            op=frame[4]
            if op==wire.CAPS:
                return (SimpleNamespace(type="sysex",data=
                        wire.encode_reply(wire.CAPS,nonce,0,0)),)
            return (
                SimpleNamespace(type="sysex",data=
                    wire.encode_reply(wire.READ128,nonce+1,2,5,b"\xff"*128)),
                SimpleNamespace(type="sysex",data=
                    wire.encode_reply(wire.READ128,nonce,2,4,b"\xdd"*128)),
                SimpleNamespace(type="sysex",data=
                    wire.encode_reply(wire.READ128,nonce,2,5,raw))
            )
        rx=Rx(reply,empty=2);tx=Tx(rx)
        s=reader.probe_caps(rx,tx,MIDO,nonce,
                            monotonic=clk.monotonic,sleep=clk.sleep)
        self.assertEqual(s,nonce)
        stats=reader.Metrics()
        got=reader.exchange(rx,tx,MIDO,wire.READ128,nonce,
                            sector=2,index=5,metrics=stats,
                            monotonic=clk.monotonic,sleep=clk.sleep)
        self.assertEqual(got,raw)
        self.assertEqual(stats.acks,1)
        self.assertEqual(stats.empty_polls,2)
        self.assertEqual(clk.sleeps,[.002]*4)
        with self.assertRaisesRegex(reader.Stop,"CAPS MUST"):
            reader.read_sector(rx,tx,MIDO,nonce,0,caps_ok=False)

    def test_wrong_crc_status_and_short_matching_ack_stop(self):
        nonce=55
        raw=wire.encode_reply(wire.READ128,nonce,1,6,b"x"*128)
        invalid=bytearray(raw);invalid[-1]^=1
        for answer in (bytes(invalid),raw[:-1],
                       wire.encode_reply(wire.READ128,nonce,1,6,
                                         b"x"*128,status=wire.LOCKED)):
            rx=Rx(lambda p:[SimpleNamespace(type="sysex",data=answer)])
            tx=Tx(rx)
            with self.subTest(len=len(answer)):
                with self.assertRaisesRegex(reader.Stop,"corrupt/malformed"):
                    reader.exchange(rx,tx,MIDO,wire.READ128,nonce,
                                    sector=1,index=6)

    def test_two_attempts_timeout_and_does_not_read_fm821(self):
        clk=Clock();nonce=67
        old=wire.encode_reply(wire.READ128,nonce+1,1,3,b"y"*128)
        rx=Rx(lambda req:[SimpleNamespace(type="sysex",data=old)])
        tx=Tx(rx)
        with self.assertRaisesRegex(reader.Stop,"timeout"):
            reader.exchange(rx,tx,MIDO,wire.READ128,nonce,
                            sector=1,index=3,
                            monotonic=clk.monotonic,sleep=clk.sleep)
        self.assertEqual(len(tx.sent),2)
        self.assertGreaterEqual(clk.t,8.)
        self.assertEqual(set(clk.sleeps),{.002})
        src=(ROOT/"companion/bboy_beta183_drum_bulk_read.py").read_text()
        self.assertNotIn("open_output(",src)
        self.assertNotIn("probe_identity(",src)
        self.assertNotIn("mflasher.",src)
        self.assertNotIn("flash_write(",src)

    @classmethod
    def setUpClass(cls):
        prev.B180PerfReviewTests.setUpClass()
        cls.original=prev.B180PerfReviewTests()
        cls.raw=cls.original.raw
        cls.plain=cls.original.plain

    def test_complete_two_pass_56_sector_virtual_midi_crc_and_BBD1_16pads(self):
        def reply(frame):
            op=frame[4]
            nonce=frame[5]|(frame[6]<<7)
            sector=frame[7]
            chunk=frame[8]|(frame[9]<<7)
            if op==wire.CAPS:
                msg=wire.encode_reply(wire.CAPS,nonce,0,0)
            elif op==wire.READ128:
                offset=4096*sector+128*chunk
                msg=wire.encode_reply(wire.READ128,nonce,sector,chunk,
                                       self.raw[offset:offset+128])
            else:
                raise AssertionError("NO BULK WRITE OPCODE EVER ALLOWED")
            return (SimpleNamespace(type="sysex",data=msg),)
        rx=Rx(reply);tx=Tx(rx)
        report=reader.capture_with_virtual_transport(rx,tx,MIDO)
        self.assertEqual(report["drum_raw"],self.raw)
        self.assertEqual(report["drums"],self.plain)
        self.assertTrue(report["double_read_56_sectors_verified"])
        self.assertTrue(report["all_16_pads_validated"])
        self.assertEqual(report["bulk_profile"]["accepted_double_read_acks"],
                         3584)
        self.assertEqual(report["bulk_profile"]["received_bytes"],458752)
        self.assertEqual(len(tx.sent),3585)
        self.assertEqual(
            sum(frame[4]==wire.CAPS for frame in tx.sent),1)
        self.assertEqual(
            sum(frame[4]==wire.READ128 for frame in tx.sent),3584)

    def test_BBD1_second_pass_corruption_fails_closed(self):
        raw=self.raw
        calls={}
        def fake(sector):
            calls[sector]=calls.get(sector,0)+1
            block=bytearray(raw[4096*sector:4096*(sector+1)])
            if sector==21 and calls[sector]==2:block[0]^=1
            return bytes(block)
        with self.assertRaisesRegex(reader.Stop,"DOUBLE READ mismatch"):
            reader.capture_two_passes(fake)

    def test_C_source_compiles_and_executes_full_3584_bulk_commands(self):
        cc=shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if cc is None:
            self.skipTest("No local C compiler; cannot verify native host C core")
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/"b183-native-core-host-test"
            cmd=[cc,"-std=c99","-O2","-Wall","-Wextra","-Werror",
                 "-I",str(ROOT/"hardware/ac791n/project"),
                 str(ROOT/"tests/beta124/fixtures/beta183_bulk_core_harness.c"),
                 "-o",str(out)]
            compiled=subprocess.run(cmd,capture_output=True,text=True,
                                    timeout=45)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            executed=subprocess.run([str(out)],capture_output=True,
                                    text=True,timeout=45)
            self.assertEqual(executed.returncode,0,executed.stderr)
            self.assertIn("PASS B183 C read-only 128B",executed.stdout)

if __name__=="__main__":
    unittest.main()
