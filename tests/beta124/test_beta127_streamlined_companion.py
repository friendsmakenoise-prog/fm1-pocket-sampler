"""Beta127 simpler FM816 Companion / verified faster transfer host regression.

No physical USB, firmware flash or NOR write. Proves:
- latest first-swap bank is automatically used for the next WAV edit;
- 15 nonselected voices preserved, even with BN25 prior receipt;
- standard mode one source read + post-read, thorough two + post-read;
- both save raw sector receipts and refuse stale physical bytes;
- full installed Beta1.2.6 app can be cloned without changing its files.
"""
from __future__ import annotations
import json
import shutil
from pathlib import Path
import plistlib
import struct
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts"),
              str(ROOT/"tests/beta124")]
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as plan
import bboy_beta126_drum_wire as wire
import bboy_beta127_workflow as workflow
import beta126_drum_swap as live
import beta126_fm816_resume_from_verified_receipt as resume
import install_beta127_streamlined_companion as installer
import test_beta126_fm816_writer as fixture

class Endpoints:
    def __enter__(self):return self
    def __exit__(self,*args):return False
class FakeMidi:
    def open_input(self,name):return Endpoints()
    def open_output(self,name):return Endpoints()
class FakeUSB:
    def list_ports(self):
        return type("Ports",(),{"inputs":("Felucca",),"outputs":("Felucca",)})()
    def probe_identity(self,a,b,timeout=3.0):return "FM-1_816"
    def _mido(self):return FakeMidi()

class StreamlinedWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM816WriterParity.setUpClass()
        cls.fx=fixture.FM816WriterParity

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.fwsc=self.folder/"FM816.fwsc"
        self.fwsc.write_bytes(self.fx.candidate)
        self.wav=self.folder/"SNARE2.wav"
        with wave.open(str(self.wav),"wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16000)
            out.writeframes(struct.pack("<"+"h"*1000,
                     *(int(18000*((i%16)/16-.5)) for i in range(1000))))
        self.first_kit=self.fx.fx.kit.replace_key(2,b"\x8a"*950,"FIRST SNARE")
        self.first=wire.build_transition(self.fx.plain,self.first_kit,2)
        self.receipt=live._archive_before_begin(self.first,
            {s.index:s.old for s in self.first.modified},self.folder)
        with (self.receipt/"physical_transfer_receipt.json").open("x") as fp:
            json.dump({"firmware_identity":"FM-1_816",
                       "physical_key":2,
                       "all_changed_raw_sectors_readback_verified":True,
                       "new_bbd1_sha256":wire.sha(self.first.new_bank),
                       "changed_sector_indices":[s.index for s in self.first.modified]},fp)
        a=patch.object(plan,"FWSC_SHA256",wire.sha(self.fx.candidate))
        b=patch.object(plan,"KICK_BBD1_SHA256",wire.sha(self.fx.bank))
        c=patch.object(workflow,"FIRMWARE_CANDIDATES",(self.fwsc,))
        for item in (a,b,c):
            item.start();self.addCleanup(item.stop)

    def test_auto_latest_receipt_and_next_pad_preserves_first(self):
        self.assertEqual(workflow.latest_receipt(self.folder),self.receipt)
        self.assertEqual(workflow.discover_firmware(),self.fwsc)
        base,edited,transition=workflow.prepare_wav(
            9,self.wav,backup_root=self.folder)
        self.assertEqual(base.receipt,self.receipt)
        self.assertEqual(base.bank,self.first.new_bank)
        self.assertEqual(transition.key,9)
        self.assertEqual(transition.old_bank,self.first.new_bank)
        self.assertEqual(edited.samples[drums.KEY_TO_VOICE[1]],
                         self.first_kit.samples[drums.KEY_TO_VOICE[1]])
        self.assertTrue(all(wire.allowed(9,s.index)
                            for s in transition.modified))
        self.assertTrue(transition.proof["crc16_unchanged"])

    def test_latest_receipt_sorted_by_utc_not_pad_number(self):
        older=self.folder/"Pad09_20261110T230000000000Z"
        newer=self.folder/"Pad03_20991111T000000000000Z"
        shutil.copytree(self.receipt,older)
        shutil.copytree(self.receipt,newer)
        self.assertEqual(workflow.latest_receipt(self.folder),newer)
        self.assertNotEqual(workflow.latest_receipt(self.folder),older)

    def test_latest_incomplete_receipt_cannot_silently_use_older(self):
        newest=self.folder/"Pad16_99999999T999999999999Z"
        newest.mkdir()
        with self.assertRaises((plan.Stop,workflow.Stop,ValueError)):
            workflow.latest_receipt(self.folder)

    def test_source_read_optimization_keeps_post_verify_readback(self):
        base,edited,transition=workflow.prepare_wav(
            9,self.wav,backup_root=self.folder)
        for source_reads in (1,2):
            state={"verified":False,"calls":[]}
            def exchange(rx,tx,mido,op,nonce,**kwargs):
                state["calls"].append(op)
                if op==wire.VERIFY:
                    state["verified"]=True
                    return wire.VERIFIED,b""
                if op==wire.SEAL:return wire.VERIFIED,b""
                if op==wire.CAPS:return wire.OK,b""
                return wire.ACCEPT,b""
            reads=[]
            def read(rx,tx,mido,sector,nonce,progress=None):
                reads.append((sector,state["verified"]))
                s=next(s for s in transition.modified if s.index==sector)
                return s.new if state["verified"] else s.old
            with patch.object(live,"_usb",return_value=FakeUSB()),\
                 patch.object(live,"_exchange",side_effect=exchange),\
                 patch.object(live,"_read_sector",side_effect=read):
                dest,receipt=live.send(transition,"Felucca",
                     "I ACCEPT FM816 APP FLASH RISK",
                     source_reads=source_reads,
                     confirm=lambda:None,backup_dir=self.folder)
            n=len(transition.modified)
            self.assertEqual(len(reads),(source_reads+1)*n)
            self.assertEqual(sum(after for _,after in reads),n)
            self.assertEqual(state["calls"].count(wire.DATA),128*n)
            self.assertTrue(receipt["all_changed_raw_sectors_readback_verified"])
            self.assertTrue(receipt["post_verify_independent_raw_sector_readback"])
            info=json.loads((dest/"manifest.json").read_text())
            self.assertEqual(info["pre_erase_physical_reads_per_sector"],source_reads)
            self.assertEqual(info["two_physical_reads_per_changed_sector"],
                             source_reads==2)
            # Receipt can still seed a later drum edit; it retains
            # strong independent final readback despite quick mode.
            reviewed=resume.inspect_receipt(dest,self.fwsc)
            self.assertEqual(reviewed["new_bank_sha256"],
                             wire.sha(transition.new_bank))
        # A mismatched physical source stops before ANY BEGIN/SELECT.
        actions=[]
        def exchange(rx,tx,mido,op,nonce,**kwargs):
            actions.append(op)
            return wire.OK,b""
        with patch.object(live,"_usb",return_value=FakeUSB()),\
             patch.object(live,"_exchange",side_effect=exchange),\
             patch.object(live,"_read_sector",return_value=b"\x11"*4096):
            with self.assertRaises(live.Stop):
                live.send(transition,"Felucca",
                    "I ACCEPT FM816 APP FLASH RISK",
                    source_reads=1,confirm=lambda:None,backup_dir=self.folder)
        self.assertEqual(actions,[wire.CAPS])

class StreamlinedFullClone(unittest.TestCase):
    def test_clones_full_app_preserving_parent_and_old_tabs(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            src=base/"Beta1.2.6.app";dst=base/"Beta1.2.7.app"
            rt=src/"Contents/Resources/CompanionRuntime"
            rt.mkdir(parents=True)
            exe=src/"Contents/MacOS"/"B-Boy"
            exe.parent.mkdir()
            exe.write_bytes(b"native launcher")
            meta={
                "CFBundleIdentifier":"com.bboy.complete"+installer.prior.SUFFIX,
                "CFBundleName":installer.prior.DISPLAY,
                "CFBundleDisplayName":installer.prior.DISPLAY,
                "CFBundleExecutable":"B-Boy"}
            with (src/"Contents/Info.plist").open("wb") as fp:plistlib.dump(meta,fp)
            tab=(
                "import bboy_beta126_drum_ui as drum_ui\n"
                "# BBOY_ABC_BATCH_RESTORE_V1\n"
                "# FM-1_816\n"
                "# bass_ui.attach(self, dx)\n"
                "# drum_ui.attach(self, drums)\n"
                "# def restore_abc_batch_archive(self)\n"
                "def output(kind,value,self,json):\n"
                "    if kind=='done':\n"
                "        self.status.set('PASS: ' + json.dumps(value, sort_keys=True, default=str))\n"
            )
            (rt/installer.TAB).write_text(tab)
            (rt/installer.MAIN).write_text(
                "def title(): return 'FM-1_805 Library-Safe Lab'\n")
            for name in installer.full.FILES:
                p=rt/name
                if not p.exists():p.write_text("# retained module\n")
            for name in ("bboy_beta126_drum_ui.py","bboy_beta126_drum_plan.py",
                         "bboy_beta126_drum_wire.py","beta126_drum_swap.py",
                         "bboy_beta124_drum_bank.py","beta125_crc_neutral_drum.py"):
                p=rt/name
                if not p.exists():p.write_text("# legacy module\n")
            source_snapshot={p.name:p.read_bytes() for p in rt.iterdir()}
            a,b,info,new_tab,new_main,modules=installer.inspect(src,dst)
            self.assertIn(installer.NEW,new_tab)
            self.assertNotIn(installer.OLD,new_tab)
            self.assertIn("FM-1_816",new_main)
            with patch.object(installer.full,"codesign",return_value=None):
                installer.install(a,b,info,new_tab,new_main,modules)
            self.assertTrue(installer.verify(dst,info,new_tab,new_main,modules))
            self.assertEqual(source_snapshot,{p.name:p.read_bytes()
                                              for p in rt.iterdir()})
            with self.assertRaisesRegex(installer.Stop,"already exists"):
                installer.install(a,b,info,new_tab,new_main,modules)

if __name__=="__main__":
    unittest.main()
