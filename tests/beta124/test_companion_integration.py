"""Beta124 full FM812 Companion integration is offline and patch-targeted."""
from __future__ import annotations
import ast
import importlib.util
import plistlib
import tempfile
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
P=ROOT/"scripts/install_beta124_drum_companion.py"
spec=importlib.util.spec_from_file_location("beta124_companion_installer",P)
installer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

class FullCompanionPatch(unittest.TestCase):
    def test_patches_single_existing_bank_transfer_not_new_app(self):
        mock_source=(
            "def build(self, sections, dx, ttk, bass_ui):\n"
            "    if True:\n"
            "        B_BOY = 'FM-1_812'  # B-BOY  # bboy_beta123_bass_ui\n"
            "        sections.add(dx, text='  DX7 bank  ')\n"
            "        self.sections = sections\n"
            "        bass_ui.attach(self, dx)\n"
        )
        patched=installer.changes_for_ui(mock_source)
        ast.parse(patched)
        self.assertIn("drum_ui.attach(self, drums)",patched)
        self.assertIn("bass_ui.attach(self, dx)",patched)
        self.assertEqual(patched.count("sections.add(dx, text='  DX7 bank  ')"),1)
        self.assertEqual(patched.count("sections.add(drums, text='  16 Drum Kit (offline)  ')"),1)

    def test_rejects_wrong_firmware_or_double_hook(self):
        src=(
            "def build(self, sections, dx, ttk, bass_ui):\n"
            "    if True:\n"
            "        B_BOY = 'FM-1_812'  # B-BOY  # bboy_beta123_bass_ui\n"
            "        sections.add(dx, text='  DX7 bank  ')\n"
            "        self.sections = sections\n"
            "        bass_ui.attach(self, dx)\n"
        )
        with self.assertRaises(RuntimeError):
            installer.changes_for_ui(src.replace("FM-1_812","FM-1_811"))
        with self.assertRaises(RuntimeError):
            installer.changes_for_ui(src+src)

    def test_new_ui_and_offline_bank_modules_parse(self):
        for name in ("bboy_beta124_drum_bank.py","bboy_beta124_drum_ui.py"):
            ast.parse((ROOT/"companion"/name).read_text(),filename=name)

    def test_check_existing_full_clone_is_read_only_but_install_refuses(self):
        mock=(
            "def build(self, sections, dx, ttk, bass_ui):\\n"
            "    if True:\\n"
            "        B_BOY = 'FM-1_812'  # B-BOY bboy_beta123_bass_ui\\n"
            "        sections.add(dx, text='  DX7 bank  ')\\n"
            "        self.sections = sections\\n"
            "        bass_ui.attach(self, dx)\\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/"Full FM812.app"
            clone=root/"Beta124 Drum Lab.app"
            for app in (source,clone):
                rt=app/"Contents/Resources/CompanionRuntime"
                rt.mkdir(parents=True)
                (app/"Contents/MacOS").mkdir(parents=True)
                (app/"Contents/MacOS/BBoy").write_text("native launcher fixture")
                (rt/"bboy_companion.py").write_text(
                    'BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER')
                (rt/"bboy_dx7_wire_legacy.py").write_text("DX7")
                (rt/"bboy_beta123_bass_bank.py").write_text("BASS")
                (rt/"BBOY_Bass10_seed.bin").write_bytes(b"x")
            base={"CFBundleIdentifier":"org.bboy.fm812",
                  "CFBundleExecutable":"BBoy"}
            (source/"Contents/Info.plist").write_bytes(plistlib.dumps(base))
            meta=dict(base)
            meta["CFBundleIdentifier"]=base["CFBundleIdentifier"]+installer.SUFFIX
            meta["CFBundleName"]="B-Boy Companion Beta 1.2.4 FM812 Drum Lab"
            (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
            (source/"Contents/Resources/CompanionRuntime/bboy_beta120_banks.py").write_text(mock)
            updated=installer.changes_for_ui(mock)
            rtd=clone/"Contents/Resources/CompanionRuntime"
            (rtd/"bboy_beta120_banks.py").write_text(updated)
            for module in installer.ADDED:
                (rtd/module).write_bytes((ROOT/"companion"/module).read_bytes())
            original=(rtd/"bboy_beta120_banks.py").read_bytes()
            a,b,info,patch=installer.inspect(source,clone)
            self.assertEqual((a,b),(source,clone))
            self.assertEqual(patch,updated)
            self.assertTrue(installer.verify_existing_clone(b,info,patch))
            self.assertEqual((rtd/"bboy_beta120_banks.py").read_bytes(),original)
            with self.assertRaisesRegex(RuntimeError,"destination already exists"):
                installer.install(a,b,info,patch)
            (rtd/"bboy_beta124_drum_ui.py").write_text("stale file")
            with self.assertRaisesRegex(RuntimeError,"different version"):
                installer.verify_existing_clone(b,info,patch)

    def test_source_and_destination_cannot_be_same(self):
        with tempfile.TemporaryDirectory() as folder:
            app=Path(folder)/"FM812.app"
            app.mkdir()
            with self.assertRaisesRegex(RuntimeError,"source and destination"):
                installer.inspect(app,app)

    def test_installer_has_no_hardware_calls(self):
        source=P.read_text()
        self.assertNotIn("mido.Message",source)
        self.assertNotIn("os.system",source)
        self.assertNotIn("fl_erase",source)

if __name__=="__main__":unittest.main()
