"""Resume verified first FM816 hardware swap from a physical receipt.

Pure synthetic UFW/USB host mocks: no connected device, no firmware
flash, and no real NOR writes. Covers old/new 16 drum CRCs, encrypted
physical sector saved-backup ledger, export to a NEW editable kit,
and next single-pad transfer preserving the previous custom SNARE.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_wire as wire
import bboy_beta126_drum_plan as planner
import beta126_drum_swap as live
import beta126_fm816_resume_from_verified_receipt as resume
import test_beta126_fm816_writer as fixture

class SyntheticPort:
    inputs=("Felucca",)
    outputs=("Felucca",)

class FakeEndpoint:
    def __enter__(self):return self
    def __exit__(self,typ,value,trace):return False

class FakeMido:
    def open_input(self,port):return FakeEndpoint()
    def open_output(self,port):return FakeEndpoint()

class FakeUSB:
    def list_ports(self):return SyntheticPort()
    def probe_identity(self,tx,rx,timeout=3.0):return "FM-1_816"
    def _mido(self):return FakeMido()

class FM816ResumeFromReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM816WriterParity.setUpClass()
        cls.fx=fixture.FM816WriterParity

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fwsc=self.root/"synthetic.fwsc"
        self.fwsc.write_bytes(self.fx.candidate)
        self.snare=self.fx.fx.kit.replace_key(2,b"\x77"*1000,"NEW SNARE")
        self.plan=wire.build_transition(self.fx.plain,self.snare,2)
        self.receipt=live._archive_before_begin(self.plan,
            {x.index:x.old for x in self.plan.modified},self.root)
        with (self.receipt/"physical_transfer_receipt.json").open("x") as stream:
            json.dump({"firmware_identity":"FM-1_816","physical_key":2,
                       "new_bbd1_sha256":wire.sha(self.plan.new_bank),
                       "changed_sector_indices":[x.index for x in self.plan.modified],
                       "all_changed_raw_sectors_readback_verified":True,
                       "not_power_loss_atomic":True},stream)
        old_sha=planner.FWSC_SHA256
        old_bank_sha=planner.KICK_BBD1_SHA256
        self.pin1=patch.object(planner,"FWSC_SHA256",wire.sha(self.fx.candidate))
        self.pin2=patch.object(planner,"KICK_BBD1_SHA256",wire.sha(self.fx.bank))
        self.pin1.start();self.pin2.start()
        self.addCleanup(self.pin2.stop);self.addCleanup(self.pin1.stop)

    def test_restore_exact_current_16_voices_for_next_edit(self):
        data=resume.inspect_receipt(self.receipt,self.fwsc)
        self.assertEqual(data["new_bank"],self.plan.new_bank)
        self.assertEqual([s.index for s in data["sectors"]],
                         [x.index for x in self.plan.modified])
        recovered=resume.kit_from_verified_bank(data)
        self.assertEqual(recovered.samples,self.snare.samples)
        self.assertEqual(recovered.names,self.snare.names)
        output=self.root/"CURRENT_FM816_AFTER_SNARE.bbdk"
        self.assertEqual(resume.export_kit(data,output),output)
        self.assertEqual(drums.Kit.load(output).samples,self.snare.samples)
        with self.assertRaisesRegex(resume.Stop,"NEW"):
            resume.export_kit(data,output)
        # Edit a completely different physical pad starting from the
        # RECOVERED new snare, not the original pre-swap drum kit.
        subsequent=drums.Kit.load(output).replace_key(3,b"\x68"*1100,"NEW HAT")
        next_kit=self.root/"NEXT_PAD03.bbdk"
        subsequent.save(next_kit)
        next_plan=planner.prepare(self.fwsc,next_kit,3,self.receipt)
        self.assertTrue(all(wire.allowed(3,s.index) for s in next_plan.modified))
        self.assertEqual(next_plan.old_bank,self.plan.new_bank)
        self.assertEqual(next_plan.proof["physical_key"],3)
        self.assertEqual(next_plan.proof["crc16_unchanged"],True)
        snare_voice=drums.KEY_TO_VOICE[1]
        self.assertEqual(resume.kit_from_verified_bank(data).samples[snare_voice],
                         self.snare.samples[snare_voice])
        with self.assertRaisesRegex(Exception,"unselected"):
            planner.prepare(self.fwsc,next_kit,3)

    def test_receipt_with_tampered_source_sector_or_lost_proof_fails(self):
        good=resume.inspect_receipt(self.receipt,self.fwsc)
        self.assertTrue(good["physical_receipt_claims_double_readback"])
        saved=self.receipt/"old_sector_17_06b000.bin"
        orig=saved.read_bytes()
        saved.write_bytes(bytes((orig[0]^1,))+orig[1:])
        with self.assertRaisesRegex(resume.Stop,"raw pre-erase"):
            resume.inspect_receipt(self.receipt,self.fwsc)
        saved.write_bytes(orig)
        file=self.receipt/"physical_transfer_receipt.json"
        record=json.loads(file.read_text())
        record["all_changed_raw_sectors_readback_verified"]=False
        file.write_text(json.dumps(record))
        with self.assertRaises((resume.Stop,planner.Stop)):
            resume.inspect_receipt(self.receipt,self.fwsc)

    def test_tampered_bn25_audio_and_sector_order_fails(self):
        new=self.receipt/"new_drums_expected.bbd1"
        raw=bytearray(new.read_bytes())
        raw[2*4096]^=1
        new.write_bytes(raw)
        with self.assertRaises((resume.Stop,planner.Stop)):
            resume.inspect_receipt(self.receipt,self.fwsc)
        new.write_bytes(self.plan.new_bank)
        report_file=self.receipt/"physical_transfer_receipt.json"
        report=json.loads(report_file.read_text())
        report["changed_sector_indices"]=[0,1,17,18]
        report_file.write_text(json.dumps(report))
        with self.assertRaisesRegex(resume.Stop,"sector list"):
            resume.inspect_receipt(self.receipt,self.fwsc)

    def test_optional_probe_only_caps_and_double_reads(self):
        record=resume.inspect_receipt(self.receipt,self.fwsc)
        ops=[]
        reads=[]
        def exchange(rx,tx,mido,op,nonce,**kwargs):
            ops.append(op)
            return wire.OK,b""
        def read(rx,tx,mido,idx,nonce):
            reads.append(idx)
            return next(s.new for s in record["sectors"] if s.index==idx)
        with patch.object(resume.transfer,"_usb",return_value=FakeUSB()),\
             patch.object(resume.transfer,"_exchange",side_effect=exchange),\
             patch.object(resume.transfer,"_read_sector",side_effect=read):
            results=resume.probe(record,"Felucca")
        self.assertEqual(ops,[wire.CAPS])
        self.assertEqual(reads,[n for s in record["sectors"]
                                 for n in (s.index,s.index)])
        self.assertEqual(len(results),len(record["sectors"]))
        bad=bytes([record["sectors"][0].new[0]^1])+record["sectors"][0].new[1:]
        with self.assertRaisesRegex(resume.Stop,"physical NOR differs"):
            resume.compare_physical(record["sectors"][0],bad,bad)

    def test_module_contains_no_device_write_requests(self):
        source=(ROOT/"scripts/beta126_fm816_resume_from_verified_receipt.py").read_text()
        for danger in ("wire.BEGIN","wire.SELECT","wire.DATA",
                       "wire.SEAL","wire.VERIFY","wire.ABORT",
                       "live.send(","transfer.send(","fl_wren("):
            self.assertNotIn(danger,source)
        self.assertIn("wire.CAPS",source)
        self.assertIn("transfer._read_sector(",source)

if __name__=="__main__":
    unittest.main()
