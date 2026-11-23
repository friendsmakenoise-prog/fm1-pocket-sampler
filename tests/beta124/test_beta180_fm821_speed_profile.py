"""B180 FM821 read-only performance model and transport regression tests.

Synthetic sounds and simulation-only MIDI, NEVER touch a device.
No actual speedup claim without an FM821 hardware benchmark.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta180_fm821_speed_profile as fast
import bboy_beta179_fm821_readonly_backup as base
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_wire as wire
import stageaz_fwsc as fw

def response(op,nonce,sector=0,index=0,data=b"",status=None):
    if status is None:
        status=wire.OK if op==wire.CAPS else wire.ACCEPT
    packet=bytearray(wire.PFX+bytes((wire.ACK,op,nonce&127,nonce>>7,
                                    sector,index,0,status)))
    if data:
        assert len(data)==32
        for b in data:
            packet.extend((b>>4,b&15))
    packet.append((127-(sum(packet)&127))&127)
    assert len(packet)==(77 if data else 13)
    return SimpleNamespace(type="sysex",data=bytes(packet))

class VirtualClock:
    def __init__(self):
        self.t=0.
        self.sleeps=[]
    def monotonic(self):
        return self.t
    def sleep(self,delta):
        self.sleeps.append(delta)
        self.t+=delta

class WireRX:
    def __init__(self,create_reply,delay_empty_polls=0):
        self.make=create_reply
        self.queue=[]
        self.waits=delay_empty_polls
        self.send_count=0
    def iter_pending(self):
        if self.waits>0 and self.queue:
            self.waits-=1
            return iter(())
        values=self.queue
        self.queue=[]
        return iter(values)
    def accept(self,frame):
        self.send_count+=1
        self.queue=list(self.make(frame))

class WireTX:
    def __init__(self,rx):
        self.rx=rx
        self.sent=[]
    def send(self,event):
        assert event.type=="sysex"
        raw=bytes(event.data)
        self.sent.append(raw)
        self.rx.accept(raw)

MIDO=SimpleNamespace(Message=lambda kind,**kw:SimpleNamespace(type=kind,**kw))

class B180PerfReviewTests(unittest.TestCase):
    def test_workload_is_exact_and_no_new_opcodes(self):
        work=fast.expected_work()
        self.assertEqual(work["per_bank_32byte_read_replies"],
                         {"samples_ABC":14400,"dx7_bass":512,"drums_BBD1":14336})
        self.assertEqual(work["total_32byte_read_replies"],29248)
        self.assertEqual(work["total_physical_audio_and_bank_read_bytes"],935936)
        self.assertEqual(
            work["0x05"]["potential_total_delta_if_exactly_one_empty_poll_per_drum_reply_s"],
            57.344)
        self.assertFalse(work["0x05"]["actual_hardware_speedup_proven"])
        self.assertEqual(fast.POLL_SECONDS,0.002)
        self.assertEqual(fast.ORIGINAL_POLL_SECONDS,0.006)
        self.assertEqual((wire.CAPS,wire.READ),(0x20,0x27))

    def test_exact_one_read_reply_preserves_data_and_checksum(self):
        nonce=1769
        data=bytes(range(32))
        def replies(frame):
            self.assertEqual(frame,wire.packet(wire.READ,nonce,slot=17,index=53))
            return (response(wire.READ,nonce,sector=17,index=53,data=data),)
        rx=WireRX(replies)
        tx=WireTX(rx)
        counter=fast.Counters()
        timer=VirtualClock()
        value=fast._read_exchange(rx,tx,MIDO,wire.READ,nonce,sector=17,index=53,
            metrics=counter,monotonic=timer.monotonic,sleep=timer.sleep)
        self.assertEqual(value,data)
        self.assertEqual(counter.drums["replies"],1)
        self.assertEqual(counter.drums["requested_bytes"],32)
        self.assertEqual(len(tx.sent),1)
        self.assertEqual(timer.sleeps,[])

    def test_short_poll_retries_and_ignores_foreign_old_ack(self):
        nonce=2407
        data=bytes([0x9f])*32
        def replies(frame):
            return (SimpleNamespace(type="sysex",data=b"\x00\x01"),
                    response(wire.READ,nonce+1,sector=3,index=7,data=b"x"*32),
                    response(wire.READ,nonce,sector=3,index=7,data=data))
        rx=WireRX(replies,delay_empty_polls=2)
        tx=WireTX(rx)
        timer=VirtualClock()
        stats=fast.Counters(clock=timer.monotonic)
        self.assertEqual(fast._read_exchange(rx,tx,MIDO,wire.READ,nonce,
              sector=3,index=7,metrics=stats,
              monotonic=timer.monotonic,sleep=timer.sleep),data)
        self.assertEqual(timer.sleeps,[0.002,0.002])
        self.assertEqual(stats.drums["replies"],1)
        self.assertEqual(stats.drums["empty_polls"],2)
        self.assertEqual(stats.drums["retries"],0)

    def test_read_only_guard_rejects_any_writer_command_before_send(self):
        class NoTransport:
            def send(self,*args):raise AssertionError("device write sent")
        for op in (wire.BEGIN,wire.SELECT,wire.DATA,wire.SEAL,
                   wire.VERIFY,wire.ABORT):
            with self.subTest(op=op):
                with self.assertRaisesRegex(base.Stop,"forbids"):
                    fast._read_exchange(None,NoTransport(),MIDO,op,1769)
        with self.assertRaisesRegex(base.Stop,"sector range"):
            fast._read_exchange(None,NoTransport(),MIDO,wire.READ,1769,
                                sector=56)
        with self.assertRaisesRegex(base.Stop,"sector range"):
            fast._read_exchange(None,NoTransport(),MIDO,wire.READ,1769,
                                sector=0,index=128)

    def test_reject_matching_corrupt_reply_before_saving(self):
        nonce=671
        good=response(wire.READ,nonce,0,0,b"v"*32)
        bad=bytearray(good.data)
        bad[12]^=1
        rx=WireRX(lambda frame:[SimpleNamespace(type="sysex",data=bad)])
        tx=WireTX(rx)
        timer=VirtualClock()
        with self.assertRaisesRegex(base.Stop,"invalid B180"):
            fast._read_exchange(rx,tx,MIDO,wire.READ,nonce,
                  monotonic=timer.monotonic,sleep=timer.sleep)

    def test_wrong_nonce_only_times_out_never_treated_as_data(self):
        nonce=671
        rx=WireRX(lambda frame:[
            response(wire.READ,nonce+1,data=b"X"*32)])
        tx=WireTX(rx)
        timer=VirtualClock()
        with self.assertRaisesRegex(base.Stop,"read-only drum timeout"):
            fast._read_exchange(rx,tx,MIDO,wire.READ,nonce,
                  monotonic=timer.monotonic,sleep=timer.sleep)
        self.assertEqual(len(tx.sent),2)
        self.assertTrue(all(s==0.002 for s in timer.sleeps))
        self.assertGreaterEqual(timer.t,8.)

    @classmethod
    def setUpClass(cls):
        kit=drums.Kit(tuple(bytes([i+1])*n for i,n in
                             enumerate(drums.ORIGINAL_LENGTHS)))
        cls.plain=drums.image_from_kit(kit)
        raw=bytearray()
        for n in range(0,len(cls.plain),32):
            addr=wire.BASE+n
            raw.extend(fw.crypt(cls.plain[n:n+32],
                                fw.KEY^((addr-0x4000)>>2)))
        cls.raw=bytes(raw)
        assert len(cls.raw)==229376

    def sample_reader(self,slot):
        return {"A":b"\x0a"*76800,"B":b"\x0b"*76800,
                "C":b"\x0c"*76800}[slot]

    def dx7_reader(self):
        return b"\x47"*8192

    def drum_reader(self,sector):
        return self.raw[4096*sector:4096*(sector+1)]

    def profiled(self):
        with patch.object(base.bass,"inspect_bank",
                          return_value={"dx7_voices":50,"bass_voices":10}):
            return fast.capture_profiled(
                self.sample_reader,self.dx7_reader,self.drum_reader)

    def test_full_56_sector_double_read_and_existing_archive_validation(self):
        data=self.profiled()
        p=data["b180_profile"]
        self.assertEqual(data["drums"],self.plain)
        self.assertTrue(data["read_only_double_read_confirmed"])
        self.assertEqual(p["sections"]["sample_A"]["calls"],2)
        self.assertEqual(p["sections"]["sample_B"]["calls"],2)
        self.assertEqual(p["sections"]["sample_C"]["calls"],2)
        self.assertEqual(p["sections"]["dx7_bass"]["calls"],2)
        self.assertEqual(p["sections"]["drums_BBD1"]["calls"],112)
        self.assertEqual(p["sections"]["capture_total_including_double_reads"]["calls"],1)
        # Synthetic DX7 bytes are intentionally NOT a real BK11; keep the
        # scoped mocked DX7/Bass inspection limited to this host fixture.
        # Production physical capture still uses the genuine strict validator.
        with patch.object(base.bass,"inspect_bank",
                          return_value={"dx7_voices":50,"bass_voices":10}):
            self.assertEqual(len(base.validate(data).samples),16)

    def test_verified_archive_and_separate_privacy_minimal_performance_sidecar(self):
        data=self.profiled()
        with TemporaryDirectory() as d:
            folder=Path(d)
            with patch.object(base.bass,"inspect_bank",
                              return_value={"dx7_voices":50,"bass_voices":10}):
                saved=fast.save_snapshot(folder,"B180 Test",data)
                report=fast.verify_snapshot(saved)
                self.assertEqual(report["bank_manifest"]["device_identity"],
                                 "FM-1_821")
                self.assertEqual(report["performance"]["schema"],fast.SCHEMA)
                self.assertTrue((saved/"fm821_sound_backup.json").exists())
                self.assertTrue((saved/"b180_read_performance.json").exists())
                self.assertEqual((saved/"drums_raw_encrypted.bin").read_bytes(),self.raw)
                self.assertEqual((saved/"drums.bbd1").read_bytes(),self.plain)
                original=(saved/"fm821_sound_backup.json").read_bytes()
                self.assertNotIn(b"b180_profile",original)
                self.assertFalse(report["performance"]["ROM_light_B177_approved"])
                self.assertFalse(report["performance"]["bootloader_rescue_proven"])
                (saved/"b180_read_performance.json").write_text('{"bogus":1}')
                with self.assertRaises(base.Stop):
                    fast.verify_snapshot(saved)
                self.assertEqual((saved/"fm821_sound_backup.json").read_bytes(),
                                 original)

    def test_writer_modules_and_firmware_are_untouched(self):
        s=(ROOT/"companion/bboy_beta180_fm821_speed_profile.py").read_text()
        self.assertIn("previous.capture_from_readers",s)
        self.assertIn("previous.save_snapshot",s)
        self.assertIn("previous.verify_snapshot",s)
        self.assertIn("previous.abc._read",s)
        self.assertIn("previous.dx7._read_bank",s)
        self.assertNotIn("fw.rewrap(",s)
        self.assertNotIn("ota_fwrite(",s)
        self.assertNotIn("fl_erase(",s)
        self.assertNotIn("mflasher.",s)
        self.assertNotIn("wire.DATA,nonce",s)
        self.assertIn("ROM_light_B177_approved",s)

if __name__=="__main__":
    unittest.main()
