"""Verify owner-authorised FM813 manual trial staging; no physical firmware flash.

Unit tests use synthetic firmware and bank fixture files. The real Mac
preparation always independently verifies the owner's actual pinned
FM812 parent, FM813 candidate and current physical four-bank backup.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
p=ROOT/"scripts/beta124_fm813_prepare_manual_trial.py"
spec=importlib.util.spec_from_file_location("fm813_trial_approval_stage",p)
stage=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=stage
spec.loader.exec_module(stage)

def hashdata(data):return hashlib.sha256(data).hexdigest()

class FM813OwnerManualTrial(unittest.TestCase):
    def test_copy_is_exact_sha_pinned_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            source=base/"original.fwsc"
            dest=base/"owner_trial.fwsc"
            data=b"APPROVED SYNTHETIC TEST FWSC"
            source.write_bytes(data)
            result=stage.checked_copy(source,dest,hashdata(data))
            self.assertEqual(result["sha256"],hashdata(data))
            self.assertEqual(dest.read_bytes(),data)
            with self.assertRaisesRegex(stage.Stop,"never overwrite"):
                stage.checked_copy(source,dest,hashdata(data))
            with self.assertRaisesRegex(stage.Stop,"SHA-256 mismatch"):
                stage.checked_copy(source,base/"bad.fwsc","0"*64)

    def test_stage_full_bundle_and_verify_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            sourcefw=base/"original_fm813.fwsc"
            rollback=base/"original_fm812.fwsc"
            kit=base/"kick.bbdk"
            backup=base/"fresh_physical_FM812"
            backup.mkdir()
            fw=b"SYNTHETIC BUT PINNED FM813"
            rb=b"SYNTHETIC BUT PINNED FM812"
            sourcefw.write_bytes(fw)
            rollback.write_bytes(rb)
            kit.write_bytes(b"SYNTHETIC BBDK")
            (backup/"manifest.json").write_text('{"test_fixture": true}\n')
            originals={}
            for i,name in enumerate(stage.PRE_TRIAL_HASHES):
                data=bytes([i+1])*(76800 if name.endswith("ulaw") else 8192)
                (backup/name).write_bytes(data)
                originals[name]=hashdata(data)
            dest=base/"FM813 owner bundle"
            with patch.object(stage,"CANDIDATE",sourcefw),\
                 patch.object(stage,"PARENT",rollback),\
                 patch.object(stage,"FIRMWARE_SHA",hashdata(fw)),\
                 patch.object(stage,"ROLLBACK_SHA",hashdata(rb)),\
                 patch.object(stage,"PRE_TRIAL_HASHES",originals),\
                 patch.object(stage,"audit_inputs",return_value={"companion":"FULL FM813 COMPA"}):
                self.assertEqual(stage.prepare(dest,backup,kit),dest)
                self.assertTrue(stage.verify_staged(dest))
                self.assertEqual((dest/stage.CANDIDATE_COPY).read_bytes(),fw)
                self.assertEqual((dest/stage.ROLLBACK_COPY).read_bytes(),rb)
                self.assertEqual((dest/stage.BACKUP_DIR/"A.ulaw").read_bytes(),
                                 (backup/"A.ulaw").read_bytes())
                manifest=json.loads((dest/"TRIAL_FILES_SHA256.json").read_text())
                self.assertTrue(manifest["owner_approved_manual_trial"])
                self.assertTrue(manifest["no_flash_performed"])
                self.assertTrue(manifest["no_midi_or_usb_access"])
                with self.assertRaisesRegex(stage.Stop,"trial directory already exists"):
                    stage.prepare(dest,backup,kit)
                # An intentional single-bit mutation after staging must STOP.
                corrupted=bytearray((dest/stage.CANDIDATE_COPY).read_bytes())
                corrupted[1]^=1
                (dest/stage.CANDIDATE_COPY).write_bytes(corrupted)
                with self.assertRaisesRegex(stage.Stop,"SHA-256 mismatch"):
                    stage.verify_staged(dest)

    def test_owner_actual_firmware_hashes_are_pinned(self):
        self.assertEqual(stage.FIRMWARE_SHA,
            "061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162")
        self.assertEqual(stage.ROLLBACK_SHA,
            "e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa")
        self.assertEqual(stage.BBD1_SHA,
            "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")
        self.assertEqual(set(stage.PRE_TRIAL_HASHES),
                         {"A.ulaw","B.ulaw","C.ulaw","dx7_bass_bank.bin"})
        self.assertEqual(stage.FRESH.name,"FM812_NOR_20261107T101510247758Z")

    def test_missing_or_symlinked_source_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); real=root/"original"; real.write_bytes(b"FILE")
            shortcut=root/"symlink"; shortcut.symlink_to(real)
            with self.assertRaisesRegex(stage.Stop,"missing, symlinked"):
                stage.exact_file(shortcut,hashdata(b"FILE"),"fw")
            with self.assertRaisesRegex(stage.Stop,"missing, symlinked"):
                stage.exact_file(root/"absent",hashdata(b"FILE"),"fw")

    def test_no_hardware_port_or_updater_execution(self):
        text=p.read_text()
        for forbidden in ("mido.open_output(","mido.open_input(",
                          "subprocess.run(","fl_erase(","fl_prog(",
                          "ota_wire_send(","open_device("):
            self.assertNotIn(forbidden,text)

if __name__=="__main__":unittest.main()
