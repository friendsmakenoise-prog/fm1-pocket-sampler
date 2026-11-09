"""FM816 actual-device diagnostic: host tests for CAPS + READ ONLY.

No MIDI opened in CI; mocks prove the diagnostic cannot reach a
destructive 0x05 operation, cannot accept wrong identity or altered NOR,
and refuses source mismatch before any subsequent writes.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta126_fm816_physical_readonly_probe as diag
import bboy_beta126_drum_wire as wire

class SyntheticPorts:
    inputs=("Felucca",)
    outputs=("Felucca",)

class FakeEndpoint:
    def __enter__(self):return self
    def __exit__(self,exc_type,exc,tb):return False

class FakeMido:
    def open_input(self,name):
        if name!="Felucca":raise AssertionError("wrong input")
        return FakeEndpoint()
    def open_output(self,name):
        if name!="Felucca":raise AssertionError("wrong output")
        return FakeEndpoint()

class FakeUSB:
    ID="FM-1_816"
    def list_ports(self):return SyntheticPorts()
    def probe_identity(self,a,b,timeout=3.0):
        if a!=b or a!="Felucca":raise AssertionError("wrong device")
        return self.ID
    def _mido(self):return FakeMido()

class FM816PhysicalReadOnlyProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.changes=tuple(
            wire.SectorChange(i,bytes((j+i)&255 for j in range(4096)),
                              bytes((j+i+1)&255 for j in range(4096)))
            for i in (17,18,0,1))
        cls.transition=wire.DrumTransition(2,b"old",b"new",cls.changes,{})

    def test_exact_sector_match_and_altered_crc_rejected(self):
        for item in self.changes:
            self.assertEqual(diag.compare_double_read(item,item.old,item.old),
                             wire.sha(item.old))
            with self.assertRaisesRegex(diag.Stop,"changed between"):
                diag.compare_double_read(item,item.old,item.new)
            with self.assertRaisesRegex(diag.Stop,"does not match"):
                diag.compare_double_read(item,item.new,item.new)
            with self.assertRaisesRegex(diag.Stop,"incomplete"):
                diag.compare_double_read(item,item.old[:-1],item.old[:-1])

    def test_physical_probe_only_caps_and_reads_no_write_opcode(self):
        calls=[]
        def exchange(rx,tx,mido,op,nonce,**kwargs):
            calls.append(op)
            if op!=wire.CAPS:raise AssertionError("Destructive opcode")
            return wire.OK,b""
        read_count=[]
        def read(rx,tx,mido,sector,nonce):
            read_count.append(sector)
            expected=next(x for x in self.changes if x.index==sector)
            return expected.old
        with patch.object(diag,"plan_from_trial",return_value=self.transition),\
             patch.object(diag.live,"_usb",return_value=FakeUSB()),\
             patch.object(diag.live,"_exchange",side_effect=exchange),\
             patch.object(diag.live,"_read_sector",side_effect=read):
            report=diag.probe(Path("/no-device-fixture"),"Felucca")
        self.assertEqual(calls,[wire.CAPS])
        self.assertEqual(read_count,[17,17,18,18,0,0,1,1])
        self.assertTrue(report["all_four_old_encrypted_sectors_match"])
        self.assertTrue(report["read_only"])
        self.assertFalse(report["device_nor_writes"])
        self.assertFalse(report["app_tail_write_proven"])

    def test_wrong_device_identity_and_unsafe_port_refused(self):
        class BadUSB(FakeUSB):ID="FM-1_814"
        with patch.object(diag,"plan_from_trial",return_value=self.transition),\
             patch.object(diag.live,"_usb",return_value=BadUSB()):
            with self.assertRaisesRegex(diag.Stop,"expected FM-1_816"):
                diag.probe(Path("."),"Felucca")
        with patch.object(diag,"plan_from_trial",return_value=self.transition),\
             patch.object(diag.live,"_usb",return_value=FakeUSB()):
            with self.assertRaisesRegex(diag.Stop,"matching"):
                diag.probe(Path("."),"OtherPort")

    def test_source_contains_no_destructive_opcode_send(self):
        source=(ROOT/"scripts/beta126_fm816_physical_readonly_probe.py").read_text()
        self.assertIn("live._exchange(rx,tx,mido,wire.CAPS",source)
        self.assertIn("live._read_sector(rx,tx,mido,sector.index",source)
        for bad in ("wire.BEGIN","wire.SELECT","wire.DATA",
                    "wire.SEAL","wire.VERIFY","wire.ABORT",
                    "live.send(","mido.Message(","ota_wire_send("):
            self.assertNotIn(bad,source)

if __name__=="__main__":
    unittest.main()
