"""Host-only FM813 complete Companion recovery-clone gates.

Tests 4 firmware identity gates, exact preservation of the full existing
DX7/Bass + drum runtime, no in-place changes and mandatory no-overwrite.
"""
from __future__ import annotations
import importlib.util
import plistlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATH=ROOT/"scripts/install_beta124_fm813_companion.py"
spec=importlib.util.spec_from_file_location("fm813_complete_companion",PATH)
ins=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=ins
spec.loader.exec_module(ins)

class FM813CompleteClone(unittest.TestCase):
    def make_app(self,root):
        src=root/"Original FM812 Drum Lab.app"
        rt=src/"Contents/Resources/CompanionRuntime"
        rt.mkdir(parents=True)
        (src/"Contents/MacOS").mkdir(parents=True)
        (src/"Contents/MacOS/BBoy").write_text("native main test fixture")
        info={"CFBundleExecutable":"BBoy",
              "CFBundleIdentifier":"org.friendsmakenoise.fm812",
              "CFBundleName":"Full FM812 Drum Companion"}
        (src/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        (rt/"bboy_companion.py").write_text(
            'BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER')
        for name,anchor in ins.FILES.items():
            if name=="bboy_beta120_banks.py":
                contents=(
                    '# B-BOY FM-1_812 full companion\n'
                    'def make(self, dx, drums, bass_ui, drum_ui):\n'
                    '    bass_ui.attach(self, dx)\n'
                    '    drum_ui.attach(self, drums)\n'
                    '    title = "16 Drum Kit (offline)"\n')
            else:
                contents=anchor+"\n"
            (rt/name).write_text(contents)
        for name in ("bboy_beta123_bass_bank.py",
                    "bboy_beta124_drum_bank.py",
                    "bboy_beta124_drum_ui.py",
                    "bboy_dx7_wire_legacy.py",
                    "BBOY_Bass10_seed.bin"):
            (rt/name).write_bytes(b"unchanged full app module")
        return src,info

    def test_full_clone_retains_all_fm812_files_unmodified(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            original,info=self.make_app(root)
            target=root/"New FM813 Recovery.app"
            src,dest,actual,patched=ins.inspect(original,target)
            self.assertEqual(actual,info)
            self.assertEqual(len(patched),4)
            self.assertTrue(all(ins.OLD not in t and ins.NEW in t
                                for t in patched.values()))
            self.assertIn("drum_ui.attach(self, drums)",patched["bboy_beta120_banks.py"])
            self.assertIn("bass_ui.attach(self, dx)",patched["bboy_beta120_banks.py"])
            old={(original/"Contents/Resources/CompanionRuntime"/k).read_bytes()
                 for k in ins.FILES}
            result=ins.install(src,dest,actual,patched)
            self.assertEqual(result,target)
            self.assertTrue(ins.verify_existing(target,actual,patched))
            self.assertEqual(old,{(original/"Contents/Resources/CompanionRuntime"/k).read_bytes()
                                  for k in ins.FILES})
            cloned_rt=target/"Contents/Resources/CompanionRuntime"
            self.assertEqual((cloned_rt/"BBOY_Bass10_seed.bin").read_bytes(),
                             b"unchanged full app module")
            with self.assertRaisesRegex(RuntimeError,"destination app already exists"):
                ins.install(src,dest,actual,patched)

    def test_existing_bad_clone_must_not_be_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            original,info=self.make_app(root)
            dst=root/"Existing Other.app"
            dst.mkdir()
            src,dest,actual,patch=ins.inspect(original,dst)
            with self.assertRaises(RuntimeError):
                ins.verify_existing(dst,actual,patch)
            with self.assertRaisesRegex(RuntimeError,"destination app already exists"):
                ins.install(src,dest,actual,patch)
            self.assertTrue(dst.exists())

    def test_never_patches_working_original_or_accepts_it_as_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            src,info=self.make_app(Path(folder))
            with self.assertRaisesRegex(RuntimeError,"same Companion"):
                ins.inspect(src,src)
            with self.assertRaisesRegex(RuntimeError,"original identity/patch anchor"):
                rt=src/"Contents/Resources/CompanionRuntime"
                source=rt/"beta100_sample_swap.py"
                source.write_text("IDENTITY='FM-1_811'\n")
                ins.inspect(src,Path(folder)/"FM813.app")

    def test_never_acts_on_hardware(self):
        src=PATH.read_text()
        self.assertNotIn("mido.Message",src)
        self.assertNotIn("fl_erase",src)
        self.assertNotIn("ota_wire_send",src)
        self.assertNotIn("FM813_FWSC",src)

if __name__=="__main__":
    unittest.main()
