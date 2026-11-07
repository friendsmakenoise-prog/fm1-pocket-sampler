"""FM813 read-only hardware-trial recovery-readiness host checks.

Synthetic backup data only: we mock the *separately tested* BK11+BBS1
validator for fixtures, so these unit tests cannot be mistaken for
a physical bank backup or a successful on-device recovery.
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
import bboy_beta124_drum_bank as drums

p=ROOT/"scripts/beta124_fm813_recovery_readiness.py"
spec=importlib.util.spec_from_file_location("fm813_recovery_gate",p)
gate=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=gate
spec.loader.exec_module(gate)

class RecoveryReadinessTests(unittest.TestCase):
    def fixture(self,folder):
        directory=Path(folder)
        blobs={name:bytes([i+1])*size
               for i,(name,size) in enumerate(gate.EXPECTED_FILES.items())}
        for name,b in blobs.items():
            (directory/name).write_bytes(b)
        manifest={
            "schema":gate.SCHEMA,"firmware":"FM-1_812",
            "physical_double_read_verified":True,
            "device_modified":False,"read_only":True,
            "dx7_voices":50,"bass_voices":10,"dx7_format":"BK11+BBS1",
            "content":{name:{"bytes":len(b),
                             "sha256":hashlib.sha256(b).hexdigest()}
                       for name,b in blobs.items()}}
        (directory/"manifest.json").write_text(json.dumps(manifest))
        return manifest

    @staticmethod
    def valid_bank(*args,**kwargs):
        return {"dx7_voices":50,"bass_voices":10,"format":"BK11+BBS1"}

    def test_manifest_and_four_sha_double_read_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.fixture(tmp)
            with patch.object(gate.bass,"inspect_bank",side_effect=self.valid_bank):
                verified=gate.verify_backup(tmp)
            self.assertEqual(set(verified["banks"]),set(gate.EXPECTED_FILES))
            self.assertTrue(verified["original_physical_double_read"])
            self.assertEqual(verified["bass_voices"],10)
            self.assertEqual(verified["dx7_voices"],50)

    def test_reject_tampered_manifest_banks_and_missing_bass(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            manifest=self.fixture(folder)
            with patch.object(gate.bass,"inspect_bank",side_effect=self.valid_bank):
                manifest["physical_double_read_verified"]=False
                (folder/"manifest.json").write_text(json.dumps(manifest))
                with self.assertRaisesRegex(gate.Stop,"double-read"):
                    gate.verify_backup(folder)
                manifest["physical_double_read_verified"]=True
                (folder/"manifest.json").write_text(json.dumps(manifest))
                f=folder/"A.ulaw";bad=bytearray(f.read_bytes());bad[0]^=1;f.write_bytes(bad)
                with self.assertRaisesRegex(gate.Stop,"hash mismatch"):
                    gate.verify_backup(folder)
                f.write_bytes(bytes([1])*76800)
                manifest["bass_voices"]=0
                (folder/"manifest.json").write_text(json.dumps(manifest))
                with self.assertRaisesRegex(gate.Stop,"50 DX7"):
                    gate.verify_backup(folder)

    def test_exactly_one_kick_and_preserve_original_15(self):
        baseline=drums.Kit([
            bytes([i+1])*n for i,n in enumerate(drums.ORIGINAL_LENGTHS)])
        edited=baseline.replace_key(1,b"\x99"*125,"Tgh_K")
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"FM812_Drums_Pad01_Edited.bbdk"
            edited.save(file)
            with patch.object(gate.drums,"canonical_samples",return_value=baseline):
                result=gate.verify_one_kick_kit(file,"ignored-ref.c")
                self.assertEqual(result["internal_voice"],7)
                self.assertEqual(result["custom_kick_bytes"],125)
                self.assertTrue(result["other_15_sounds_original_byte_exact"])
                unchanged=Path(tmp)/"original.bbdk"
                baseline.save(unchanged)
                with self.assertRaisesRegex(gate.Stop,"ONLY edited physical pad"):
                    gate.verify_one_kick_kit(unchanged,"ignored-ref.c")
                extra=edited.replace_key(2,b"\x88"*125)
                twice=Path(tmp)/"two_changes.bbdk"
                extra.save(twice)
                with self.assertRaisesRegex(gate.Stop,"ONLY edited physical pad"):
                    gate.verify_one_kick_kit(twice,"ignored-ref.c")

    def test_reject_missing_full_fm813_recovery_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"Full FM812.app"
            destination=Path(tmp)/"Missing FM813.app"
            with patch.object(gate.companion,"inspect",
                return_value=(source,destination,{},{})):
                with self.assertRaisesRegex(gate.Stop,"not yet installed"):
                    gate.verify_full_recovery_companion()

    def test_off_device_only_gate_has_no_write_calls(self):
        src=p.read_text()
        for marker in ("mido.open_output","ota_wire_send","fl_erase",
                       "subprocess.run","companion.install("):
            self.assertNotIn(marker,src)

if __name__=="__main__":
    unittest.main()
