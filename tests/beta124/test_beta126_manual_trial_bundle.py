"""FM816 controlled snare trial bundle safeguards; host files only.

No owner FM-1, real M-UPGRADE, Mac application launch, device I/O or NOR writes.
"""
from __future__ import annotations
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta126_fm816_prepare_manual_trial as trial

def sha(b):return hashlib.sha256(b).hexdigest()

class FM816TrialBundle(unittest.TestCase):
    def test_checked_copy_preserves_exact_bytes_and_rejects_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"original.bin"
            dst=Path(folder)/"copy.bin"
            src.write_bytes(b"FM816"+bytes(range(128)))
            digest=sha(src.read_bytes())
            result=trial._copy(src,dst,digest)
            self.assertEqual(dst.read_bytes(),src.read_bytes())
            self.assertEqual(result["sha256"],digest)
            with self.assertRaisesRegex(trial.Stop,"existing output"):
                trial._copy(src,dst,digest)
            src.write_bytes(b"changed")
            with self.assertRaisesRegex(trial.Stop,"SHA differs"):
                trial._checked(src,digest)

    def test_symlinks_and_oversize_sources_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            src=root/"kit.bin"
            src.write_bytes(b"A"*100)
            link=root/"link.bin"
            link.symlink_to(src)
            with self.assertRaisesRegex(trial.Stop,"missing/unsafe"):
                trial._checked(link,sha(src.read_bytes()))
            with self.assertRaisesRegex(trial.Stop,"missing/unsafe"):
                trial._checked(src,sha(src.read_bytes()),max_bytes=12)

    def test_strict_staged_manifest_rejects_false_flash_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            hashes={
                trial.TRIAL_FWSC:sha(b"F816"),
                trial.GOOD_FWSC:sha(b"F814"),
                trial.OLDER_FWSC:sha(b"F812"),
                trial.ORIGINAL_KIT:sha(b"Kick"),
                trial.SNARE_KIT:sha(b"Snare"),
                trial.SOUND_DIR+"/manifest.json":sha(b"manifest"),
                trial.SOUND_DIR+"/A.ulaw":sha(b"sampleA"),
                trial.INSTRUCTIONS:sha(b"manual")
            }
            payload={
                trial.TRIAL_FWSC:b"F816",trial.GOOD_FWSC:b"F814",
                trial.OLDER_FWSC:b"F812",trial.ORIGINAL_KIT:b"Kick",
                trial.SNARE_KIT:b"Snare",
                trial.SOUND_DIR+"/manifest.json":b"manifest",
                trial.SOUND_DIR+"/A.ulaw":b"sampleA",
                trial.INSTRUCTIONS:b"manual"
            }
            files={}
            for name,data in payload.items():
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(data)
                files[name]={"sha256":sha(data),"bytes":len(data)}
            manifest={
                "stage":"BBOY-FM816-ONE-PAD-CONTROLLED-TRIAL-V1",
                "physical_key":2,
                "reviewed_fm816_sha256":hashes[trial.TRIAL_FWSC],
                "known_good_fm814_sha256":hashes[trial.GOOD_FWSC],
                "baseline_custom_kick_bbd1_sha256":hashes[trial.ORIGINAL_KIT],
                "snare_kit_sha256":hashes[trial.SNARE_KIT],
                "flash_approval_granted":False,
                "device_access":False,
                "automatic_firmware_flash_performed":False,
                "physical_write_performed":False,
                "affected_physical_sectors":[
                    "0x6b000","0x6c000","0x5a000","0x5b000"],
                "files":files
            }
            f=root/trial.MANIFEST
            f.write_text(json.dumps(manifest),encoding="utf-8")
            with ExitStack() as stack:
                stack.enter_context(patch.object(trial,"FWSC_SHA",
                    hashes[trial.TRIAL_FWSC]))
                stack.enter_context(patch.object(trial,"FM814_SHA",
                    hashes[trial.GOOD_FWSC]))
                stack.enter_context(patch.object(trial,"STATIC_BANK_SHA",
                    hashes[trial.ORIGINAL_KIT]))
                stack.enter_context(patch.object(trial.fm814,"FM812_SHA",
                    hashes[trial.OLDER_FWSC]))
                stack.enter_context(patch.object(
                    trial.previous.previous,"PRE_TRIAL_HASHES",
                    {"A.ulaw":hashes[trial.SOUND_DIR+"/A.ulaw"]}))
                self.assertTrue(trial.verify(root))
                manifest["flash_approval_granted"]=True
                f.write_text(json.dumps(manifest),encoding="utf-8")
                with self.assertRaisesRegex(trial.Stop,"trial firmware"):
                    trial.verify(root)
                manifest["flash_approval_granted"]=False
                f.write_text(json.dumps(manifest),encoding="utf-8")
                (root/trial.SNARE_KIT).write_bytes(b"tampered snare")
                with self.assertRaisesRegex(trial.Stop,"SHA differs"):
                    trial.verify(root)

    def test_source_preparer_is_offline_only(self):
        source=(ROOT/"scripts/beta126_fm816_prepare_manual_trial.py").read_text()
        self.assertIn("flash_approval_granted",source)
        self.assertIn("independent.check(ROOT)",source)
        self.assertIn("plan.prepare(FWSC_SOURCE,kit,2)",source)
        for danger in ("mido.open_output(", "ota_wire_send(",
                       "fl_wren(", "M-UPGRADE --flash"):
            self.assertNotIn(danger,source)

if __name__=="__main__":
    unittest.main()
