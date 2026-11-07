"""FM814 identity-compatible FULL Companion clone tests; no device ports.

Use the earlier FM813 installation fixture to build an actual two-level
synthetic macOS app clone; prove FM812 and FM813 sources stay intact.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"tests/beta124")]
import install_beta124_fm813_companion as c813
import test_fm813_companion_clone as fixtures

p=ROOT/"scripts/install_beta124_fm814_companion.py"
spec=importlib.util.spec_from_file_location("fm814_clone",p)
installer=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=installer
spec.loader.exec_module(installer)

class FM814FullRecoveryCloneTests(unittest.TestCase):
    @staticmethod
    def prepared_fm813(root):
        old,info=fixtures.FM813CompleteClone().make_app(root)
        destination=root/"Full FM813 Drum Bridge.app"
        src,dest,meta,changes=c813.inspect(old,destination)
        c813.install(src,dest,meta,changes)
        return old,destination

    def test_fm814_full_app_clone_does_not_mutate_fm812_or_fm813(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            initial,prior=self.prepared_fm813(root)
            dest=root/"Full FM814 Drum Bridge.app"
            s,d,info,changes=installer.identify(prior,dest)
            self.assertEqual(len(changes),4)
            self.assertTrue(all("FM-1_813" not in x and "FM-1_814" in x
                                for x in changes.values()))
            source_files={(prior/"Contents/Resources/CompanionRuntime"/k).read_bytes()
                          for k in changes}
            self.assertEqual(installer.install(s,d,info,changes),dest)
            self.assertTrue(installer.verify(dest,info,changes))
            self.assertEqual(
               source_files,
               {(prior/"Contents/Resources/CompanionRuntime"/k).read_bytes()
                for k in changes})
            self.assertTrue(initial.is_dir())
            self.assertTrue(prior.is_dir())
            rt=dest/"Contents/Resources/CompanionRuntime"
            self.assertTrue((rt/"bboy_beta124_drum_ui.py").is_file())
            self.assertTrue((rt/"BBOY_Bass10_seed.bin").is_file())
            with self.assertRaisesRegex(installer.Stop,"already exists"):
                installer.install(s,d,info,changes)

    def test_reject_wrong_identity_or_incomplete_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            initial,prior=self.prepared_fm813(root)
            dst=root/"FM814.app"
            rt=prior/"Contents/Resources/CompanionRuntime"
            bad=rt/"beta101_recovery.py"
            old=bad.read_bytes()
            bad.write_text("IDENTITY='FM-1_812'\n")
            with self.assertRaisesRegex(installer.Stop,"identity gate"):
                installer.identify(prior,dst)
            bad.write_bytes(old)
            missing=rt/"bboy_beta124_drum_ui.py"
            missing.unlink()
            with self.assertRaisesRegex(installer.Stop,"module missing"):
                installer.identify(prior,dst)

    def test_no_in_place_companion_rewrite_or_usb_nor(self):
        src=p.read_text()
        for forbidden in ("ota_wire_send(","mido.open_output(",
                          "fl_erase(","subprocess.run(","M-UPGRADE --flash"):
            self.assertNotIn(forbidden,src)

if __name__=="__main__":
    unittest.main()
