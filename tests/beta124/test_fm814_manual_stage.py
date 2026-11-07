"""FM814 git-ignored manual trial bundle staging (synthetic; no device).

Prove exact copy + revalidation and no-overwrite before letting the
owner's Mac stage a real FM814 package and verified historical backup.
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
sys.path.insert(0,str(ROOT/"scripts"))
import beta124_fm813_prepare_manual_trial as previous
import beta124_fm814_distinct_identity as version

p=ROOT/"scripts/beta124_fm814_prepare_manual_trial.py"
spec=importlib.util.spec_from_file_location("fm814_trial_local_test",p)
stage=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=stage
spec.loader.exec_module(stage)

def sha(x):return hashlib.sha256(x).hexdigest()

class TrialInIgnoredBuild(unittest.TestCase):
    def test_full_exact_copies_are_verified_and_corruption_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"hardware/ac791n/build"
            folder.mkdir(parents=True)
            dest=folder/"manual_FM814_trial"
            fwfile=root/"original_FM814.fwsc"
            recovery=root/"original_FM812.fwsc"
            kit=root/"custom_kick.bbdk"
            bank=root/"fresh_double_read"
            bank.mkdir()
            image=b"SYNTHETIC FM814 REVIEW FIXTURE"
            rollback=b"SYNTHETIC FM812 ROLLBACK"
            fwfile.write_bytes(image)
            recovery.write_bytes(rollback)
            kit.write_bytes(b"FICTIONAL ONE-KICK ARCHIVE")
            (bank/"manifest.json").write_text('{"test":true}')
            hashes={}
            for index,name in enumerate(previous.PRE_TRIAL_HASHES):
                payload=bytes([index+1])*(76800 if name.endswith(".ulaw") else 8192)
                (bank/name).write_bytes(payload)
                hashes[name]=sha(payload)
            with patch.object(stage,"ROOT",root),\
                 patch.object(stage,"FW",fwfile),\
                 patch.object(stage,"ROLLBACK",recovery),\
                 patch.object(stage,"VERIFIED_FM814_SHA",sha(image)),\
                 patch.object(version,"FM812_SHA",sha(rollback)),\
                 patch.object(previous,"PRE_TRIAL_HASHES",hashes),\
                 patch.object(stage,"audit",return_value=sha(image)):
                self.assertEqual(stage.build(dest,bank,kit),dest)
                self.assertTrue(stage.verify(dest))
                self.assertEqual((dest/stage.FW_FILE).read_bytes(),image)
                self.assertEqual((dest/stage.RECOVERY_FILE).read_bytes(),rollback)
                self.assertEqual((dest/stage.SOUNDS/"A.ulaw").read_bytes(),
                                 (bank/"A.ulaw").read_bytes())
                data=json.loads((dest/stage.MANIFEST).read_text())
                self.assertFalse(data["automatic_flash_performed"])
                self.assertFalse(data["physical_device_access"])
                self.assertEqual(data["fm814_sha256"],sha(image))
                with self.assertRaisesRegex(stage.Stop,"MUST be a new directory"):
                    stage.build(dest,bank,kit)
                broken=bytearray(image)
                broken[3]^=1
                (dest/stage.FW_FILE).write_bytes(broken)
                # The immutable-file checker comes from the FM813
                # staging module, and raises its own RuntimeError subclass.
                with self.assertRaisesRegex(RuntimeError,"SHA-256 mismatch"):
                    stage.verify(dest)

    def test_pin_matches_owner_actual_independent_mac_review(self):
        self.assertEqual(stage.VERIFIED_FM814_SHA,
            "33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7")

    def test_never_stages_outside_ignored_repo_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"hardware/ac791n/build").mkdir(parents=True)
            with patch.object(stage,"ROOT",root):
                with self.assertRaisesRegex(stage.Stop,"inside ignored"):
                    stage.build(root/"outside",root/"backup",root/"kit")

    def test_no_hardware_write_or_automatic_mupgrade(self):
        src=p.read_text()
        for call in ("mido.open_output(","fl_erase(","subprocess.run(",
                     "ota_wire_send(","open_device("):
            self.assertNotIn(call,src)

if __name__=="__main__":unittest.main()
