"""Offline FM816 full-Companion integration and two successive pads.

Reuses the repo's complete FM812->FM813->FM814->ABC synthetic Mac .app
fixtures; does not install on user machine or open any MIDI device.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as plan
import beta125_crc_neutral_drum as neutral
import bboy_beta126_drum_wire as wire
import beta126_drum_swap as live
import install_beta124_fm814_abc_batch_companion as abc
import install_beta126_fm816_full_companion as companion
import install_beta124_fm814_companion as c814
import install_beta124_fm813_companion as c813
import test_fm814_abc_batch_companion as fixtures
import test_beta126_fm816_writer as model

class FM816DrumPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model.FM816WriterParity.setUpClass()
        cls.old=model.FM816WriterParity

    def test_first_and_second_pad_receipt_ledger(self):
        first_kit=self.old.fx.kit.replace_key(2,b"\x72"*1000,"PAD02")
        second_kit=first_kit.replace_key(1,b"\x94"*1050,"NEWKICK")
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)
            firmware=folder/"FM816.fwsc"
            firmware.write_bytes(self.old.candidate)
            first_kit_path=folder/"FIRST.bbdk"
            first_kit.save(first_kit_path)
            second_kit_path=folder/"SECOND.bbdk"
            second_kit.save(second_kit_path)
            with patch.object(plan,"FWSC_SHA256",plan.sha(self.old.candidate)),\
                 patch.object(plan,"KICK_BBD1_SHA256",plan.sha(self.old.bank)):
                transition=plan.prepare(firmware,first_kit_path,2)
                self.assertEqual(transition.key,2)
                self.assertEqual([s.index for s in transition.modified[-2:]],[0,1])
                self.assertTrue(all(wire.allowed(2,s.index)
                                    for s in transition.modified))
                self.assertFalse(plan.summary(transition)["device_access"])
                receipt=live._archive_before_begin(transition,
                    {x.index:x.old for x in transition.modified},folder)
                with (receipt/"physical_transfer_receipt.json").open("x") as out:
                    json.dump({"firmware_identity":"FM-1_816",
                      "all_changed_raw_sectors_readback_verified":True,
                      "new_bbd1_sha256":plan.sha(transition.new_bank)},out)
                second=plan.prepare(firmware,second_kit_path,1,receipt)
                self.assertEqual(second.key,1)
                self.assertEqual(second.old_bank,transition.new_bank)
                self.assertNotEqual(second.new_bank,second.old_bank)
                self.assertEqual([s.index for s in second.modified[-2:]],[0,1])
                self.assertTrue(second.proof["crc16_unchanged"])
                with self.assertRaisesRegex(neutral.Stop,"unselected voice"):
                    plan.prepare(firmware,second_kit_path,1) # must have prior receipt

    def test_wrong_firmware_bad_receipt_and_tampered_bank_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)
            firmware=folder/"something.fwsc"
            firmware.write_bytes(self.old.candidate)
            kit=folder/"KIT.bbdk"
            self.old.fx.kit.replace_key(2,b"\xab"*500).save(kit)
            with self.assertRaisesRegex(plan.Stop,"exact"):
                plan.prepare(firmware,kit,2)
            with patch.object(plan,"FWSC_SHA256",plan.sha(self.old.candidate)),\
                 patch.object(plan,"KICK_BBD1_SHA256",plan.sha(self.old.bank)):
                with self.assertRaisesRegex(plan.Stop,"missing, symlinked"):
                    plan.prepare(firmware,kit,2,folder)
                broken=bytearray(self.old.candidate)
                broken[0]^=1
                firmware.write_bytes(broken)
                with self.assertRaises(plan.Stop):
                    plan.prepare(firmware,kit,2)

class FM816CompleteClone(unittest.TestCase):
    def test_full_abc_app_is_preserved_and_new_drum_ui_only_addition(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            _,fm813,fm814=fixtures.ABCBatchCompleteCompanionTests.create_complete_fm814(temp)
            batch_app=root/"Complete Beta 1.2.5 ABC.app"
            with patch.object(c814,"SOURCE",fm813):
                a,b,meta,tab,helper=abc.inspect(fm814,batch_app)
                abc.install(a,b,meta,tab,helper)
                runtime=c813.runtime(batch_app)
                t=runtime/abc.TAB
                original=t.read_text()
                # The synthetic full-app fixture's source lacks a literal
                # drum-import line; a real installed app already has it.
                self.assertNotIn(companion.REPLACEMENT,original)
                if companion.ORIGINAL not in original:
                    t.write_text(companion.ORIGINAL+original)
                # Critical regression: OLD 1.2.4 FM813/FM814 apps are
                # gone. Installed complete 1.2.5 is enough on its own.
                shutil.rmtree(fm813)
                shutil.rmtree(fm814)
                with patch.object(abc,"inspect",
                                  side_effect=AssertionError(
                                      "must not require older Companion app")):
                    src,dst,metadata,patched,modules=companion.inspect(
                        batch_app,root/"Complete Beta 1.2.6 Drum.app")
                self.assertIn(companion.REPLACEMENT,patched)
                self.assertIn("def restore_abc_batch_archive(self)",patched)
                self.assertIn("drum_ui.attach(self, drums)",patched)
                self.assertIn("bass_ui.attach(self, dx)",patched)
                ast.parse(patched)
                self.assertEqual(set(modules),
                    set(companion.MODULES)|set(companion.IDENTITY_CLIENTS))
                for name,module in modules.items():
                    ast.parse(module.decode(),filename=name)
                for name in companion.IDENTITY_CLIENTS:
                    self.assertIn(companion.NEW_DEVICE_ID.encode(),modules[name])
                    self.assertNotIn(companion.OLD_DEVICE_ID.encode(),modules[name])
                self.assertIn(companion.NEW_DEVICE_ID,patched)
                parent_snapshot={p.name:p.read_bytes()
                    for p in c813.runtime(batch_app).iterdir() if p.is_file()}
                # Install only inside the temporary test app; never user apps.
                with patch.object(companion.full,"codesign",return_value=None):
                    self.assertEqual(companion.install(
                        src,dst,metadata,patched,modules),dst)
                self.assertTrue(companion.verify(dst,metadata,patched,modules))
                self.assertEqual(parent_snapshot,{p.name:p.read_bytes()
                    for p in c813.runtime(batch_app).iterdir() if p.is_file()})
                for name,data in modules.items():
                    self.assertEqual((c813.runtime(dst)/name).read_bytes(),data)
                self.assertFalse(fm813.exists())
                self.assertFalse(fm814.exists())
                # Reconfirm installed v1.2.5 files have FM814 IDs unchanged.
                for name in companion.IDENTITY_CLIENTS:
                    data=(c813.runtime(batch_app)/name).read_bytes()
                    self.assertIn(companion.OLD_DEVICE_ID.encode(),data)
                    self.assertNotIn(companion.NEW_DEVICE_ID.encode(),data)
                with self.assertRaisesRegex(companion.Stop,"already exists"):
                    companion.install(src,dst,metadata,patched,modules)

    def test_source_installer_has_no_midi_nor_or_firmware_operation(self):
        src=(ROOT/"scripts/install_beta126_fm816_full_companion.py").read_text()
        for unsafe in ("mido.open_output(","ota_wire_send(","fl_erase(",
                       "M-UPGRADE --flash","fl_wren();"):
            self.assertNotIn(unsafe,src)
        ui=(ROOT/"companion/bboy_beta126_drum_ui.py").read_text()
        self.assertIn("original.attach(tab,frame)",ui)
        self.assertIn("FM816",ui)
        self.assertIn("I ACCEPT FM816 APP FLASH RISK",ui)
        self.assertIn("tab._confirm_at_device",ui)
        self.assertIn("tab._run_job",ui)

if __name__=="__main__":
    unittest.main()
