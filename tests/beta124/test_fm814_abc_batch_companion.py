"""New FM814 complete Companion A+B+C batch clone tests.

Build a synthetic, structure-faithful FULL FM812 app; clone through the
FM813 and FM814 identity-preserving installers; add the new guarded
A/B/C control to a THIRD complete app. Nothing here accesses USB/NOR.
"""
from __future__ import annotations
import ast
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"tests/beta124"),str(ROOT/"companion")]
import install_beta124_fm813_companion as c813
import install_beta124_fm814_companion as c814
import install_beta124_fm814_abc_batch_companion as batch
import beta124_fm814_abc_ui_patch as patcher
import test_fm813_companion_clone as original_fixture

class ABCBatchCompleteCompanionTests(unittest.TestCase):
    @staticmethod
    def create_complete_fm814(tmp):
        root=Path(tmp)
        original,info=original_fixture.FM813CompleteClone().make_app(root)
        rt=original/"Contents/Resources/CompanionRuntime"
        # Original fixture's tiny "BankTransfer" placeholder doesn't
        # have full Tk methods. Use the real canonical Bank Transfer tab
        # and simulate its two older installed Beta123/Beta124 tab hooks.
        tab=(ROOT/"companion/bboy_beta120_banks.py").read_text()
        tab=tab.replace("FM-1_811","FM-1_812")
        tab+=(
            "\n    def test_full_app_integrations(self,dx,drums,bass_ui,drum_ui):\n"
            "        bass_ui.attach(self, dx)\n"
            "        drum_ui.attach(self, drums)\n"
            "        return '16 Drum Kit (offline)'\n"
        )
        ast.parse(tab)
        (rt/"bboy_beta120_banks.py").write_text(tab)
        (rt/"bboy_dx7_wire.py").write_bytes(
            (ROOT/"companion/bboy_dx7_wire.py").read_bytes())
        fm813=root/"Full FM813 Drum Bridge.app"
        s,d,meta,changes=c813.inspect(original,fm813)
        c813.install(s,d,meta,changes)
        fm814=root/"Full FM814 Drum Bridge.app"
        prior,dest,inf,edit=c814.identify(fm813,fm814)
        c814.install(prior,dest,inf,edit)
        return original,fm813,fm814

    def test_inject_canonical_tab_idempotent_and_retains_old_methods(self):
        original=(ROOT/"companion/bboy_beta120_banks.py").read_text()
        original+=(
            "\n    def test_full_app_integrations(self,dx,drums,bass_ui,drum_ui):\n"
            "        bass_ui.attach(self, dx)\n"
            "        drum_ui.attach(self, drums)\n"
            "        return '16 Drum Kit (offline)'\n"
        )
        patched=patcher.patch_tab(original)
        ast.parse(patched)
        self.assertEqual(patcher.patch_tab(patched),patched)
        self.assertEqual(patched.count(patcher.MARKER),1)
        for marker in ("def send_sample(self):","def recover_sample(self):",
                       "def send_dx7(self):","def choose_abc_batch_archive(self):",
                       "def restore_abc_batch_archive(self):",
                       "Restore A + B + C (3 guarded transfers)",
                       "return abc_batch.restore_three(",
                       "self.abc_batch_active_slot = slot"):
            self.assertIn(marker,patched)
        self.assertIn("bass_ui.attach(self, dx)",patched)
        self.assertIn("drum_ui.attach(self, drums)",patched)

    def test_full_installed_app_clone_all_tabs_intact_and_source_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            original,fm813,fm814=self.create_complete_fm814(tmp)
            rt=c813.runtime(fm814)
            before={p.name:p.read_bytes()
                    for p in rt.iterdir() if p.is_file()}
            dest=Path(tmp)/"Full FM814 ABC Restore.app"
            with patch.object(c814,"SOURCE",fm813):
                src,out,meta,newtab,newhelper=batch.inspect(fm814,dest)
            self.assertEqual(batch.install(src,out,meta,newtab,newhelper),dest)
            self.assertTrue(batch.verify(dest,meta,newtab,newhelper))
            # New complete app descends from the actual verified FM814
            # macOS bundle identity, not from the FM813 parent.
            import plistlib
            source_id=plistlib.loads((fm814/"Contents/Info.plist").read_bytes())["CFBundleIdentifier"]
            new_id=plistlib.loads((dest/"Contents/Info.plist").read_bytes())["CFBundleIdentifier"]
            self.assertEqual(new_id,source_id+batch.SUFFIX)
            self.assertEqual(before,{p.name:p.read_bytes()
                              for p in rt.iterdir() if p.is_file()})
            self.assertTrue(original.exists())
            self.assertTrue(fm813.exists())
            self.assertTrue(fm814.exists())
            newrt=c813.runtime(dest)
            self.assertEqual(newrt.joinpath(batch.MODULE).read_bytes(),
                             newhelper)
            for name in batch.FULL_MODULES:
                self.assertEqual(newrt.joinpath(name).read_bytes(),rt.joinpath(name).read_bytes())
            self.assertNotEqual(newrt.joinpath(batch.TAB).read_bytes(),
                                rt.joinpath(batch.TAB).read_bytes())
            with self.assertRaisesRegex(batch.Stop,"already exists"):
                batch.install(src,out,meta,newtab,newhelper)

    def test_refuse_missing_complete_app_tab_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            original,fm813,fm814=self.create_complete_fm814(tmp)
            rt=c813.runtime(fm814)
            f=rt/"bboy_beta120_banks.py"
            source=f.read_text()
            f.write_text(source.replace("drum_ui.attach(self, drums)","pass"))
            with patch.object(c814,"SOURCE",fm813):
                with self.assertRaises((RuntimeError,patcher.Stop)):
                    batch.inspect(fm814,Path(tmp)/"New ABC.app")

    def test_no_firmware_flash_or_usb_in_installer(self):
        content=(ROOT/"scripts/install_beta124_fm814_abc_batch_companion.py").read_text()
        for term in ("mido.open_output(","fl_erase(","ota_wire_send(",
                     "M-UPGRADE --flash","BEGIN,DATA"):
            self.assertNotIn(term,content)

if __name__=="__main__":
    unittest.main()
