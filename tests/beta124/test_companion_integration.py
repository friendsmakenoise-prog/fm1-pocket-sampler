"""Beta124 full FM812 Companion integration is offline and patch-targeted."""
from __future__ import annotations
import ast
import importlib.util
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

    def test_installer_has_no_hardware_calls(self):
        source=P.read_text()
        self.assertNotIn("mido.Message",source)
        self.assertNotIn("os.system",source)
        self.assertNotIn("fl_erase",source)

if __name__=="__main__":unittest.main()
