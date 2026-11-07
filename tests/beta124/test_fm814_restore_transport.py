"""Host-only FM814 installed full-Companion bank restore transport preflight.

The fake runtime uses a synthetic 8,192-byte bank. We never open MIDI
or write NOR. Real owner Mac preflight validates the actual double-read
physical BBS1 bank and installed Companion's dynamic wire inspector.
"""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
p=ROOT/"scripts/beta124_fm814_restore_transport_preflight.py"
spec=importlib.util.spec_from_file_location("fm814_restoration_preflight",p)
checker=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=checker
spec.loader.exec_module(checker)

class FM814RestoreCompatibility(unittest.TestCase):
    @staticmethod
    def make_fixture(folder,compatible=True):
        root=Path(folder)
        backup=root/"physical_four_bank_backup"
        backup.mkdir()
        app=root/"FULL_FM814_Restore.app"
        runtime=app/"Contents/Resources/CompanionRuntime"
        runtime.mkdir(parents=True)
        synthetic=b"BBS1"+b"\x01"*(8192-4)
        (backup/"dx7_bass_bank.bin").write_bytes(synthetic)
        h=hashlib.sha256(synthetic).hexdigest()
        # The REAL installed FM814 wire module imports its companion-local
        # bboy_dx7_wire_legacy.py. Reproduce that import dependency here.
        inspection_stmt=(
            "    pass\n" if compatible else
            "    raise ValueError('padding must be erased FF')\n")
        runtime.joinpath("bboy_dx7_wire_legacy.py").write_text(
            "import hashlib\n"
            "def inspect_bank(blob):\n"
            +inspection_stmt+
            "    return dict(image_sha256=hashlib.sha256(blob).hexdigest(),"
            " voice_slots=50,bass_voices=10)\n")
        runtime.joinpath("bboy_dx7_wire.py").write_text(
            "from pathlib import Path\n"
            "import bboy_dx7_wire_legacy as legacy\n"
            "def inspect_bank(blob):\n"
            "    return legacy.inspect_bank(blob)\n"
            "def read_bank(path):\n"
            "    blob=Path(path).read_bytes()\n"
            "    inspect_bank(blob)\n"
            "    return blob\n")
        (runtime/"beta110_dx7_swap.py").write_text(
            "import bboy_dx7_wire as wire\n"
            "def inspect_file(p):\n"
            "    return wire.inspect_bank(wire.read_bank(p))\n"
            "def send(p):\n"
            "    return wire.read_bank(p)\n")
        (runtime/"bboy_beta120_banks.py").write_text(
            "def choice(dx7,path):\n"
            "    dx7.inspect_file(path)\n"
            "    dx7.send(path)\n")
        (runtime/"beta100_sample_swap.py").write_text(
            "IDENTITY='FM-1_814'\n")
        fake={"banks":{"dx7_bass_bank.bin":{"bytes":8192,"sha256":h}}}
        return backup,app,runtime,synthetic,h,fake

    def test_installed_wire_accepts_complete_bbs1_without_midi(self):
        with tempfile.TemporaryDirectory() as folder:
            backup,app,rt,bank,digest,content=self.make_fixture(folder)
            with patch.object(checker.recovery,"verify_backup",return_value=content),\
                 patch.object(checker,"PINS",{"dx7_bass_bank.bin":digest}),\
                 patch.object(checker.installer,"identify",return_value=(app,app,{},{})),\
                 patch.object(checker.installer,"verify",return_value=True),\
                 patch.object(checker.installer.fm813,"runtime",return_value=rt):
                self.assertTrue(checker.audit(backup,app))

    def test_installed_wire_rejects_bbs1_when_legacy_padding_only(self):
        with tempfile.TemporaryDirectory() as folder:
            backup,app,rt,bank,digest,content=self.make_fixture(folder,False)
            with patch.object(checker.recovery,"verify_backup",return_value=content),\
                 patch.object(checker,"PINS",{"dx7_bass_bank.bin":digest}),\
                 patch.object(checker.installer,"identify",return_value=(app,app,{},{})),\
                 patch.object(checker.installer,"verify",return_value=True),\
                 patch.object(checker.installer.fm813,"runtime",return_value=rt):
                with self.assertRaisesRegex(checker.Stop,
                                            "DO NOT ATTEMPT DX7/BASS RESTORE"):
                    checker.audit(backup,app)

    def test_missing_original_sample_identity_cannot_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            backup,app,rt,bank,digest,content=self.make_fixture(folder)
            (rt/"beta100_sample_swap.py").write_text("IDENTITY='FM-1_813'\n")
            with patch.object(checker.recovery,"verify_backup",return_value=content),\
                 patch.object(checker,"PINS",{"dx7_bass_bank.bin":digest}),\
                 patch.object(checker.installer,"identify",return_value=(app,app,{},{})),\
                 patch.object(checker.installer,"verify",return_value=True),\
                 patch.object(checker.installer.fm813,"runtime",return_value=rt):
                with self.assertRaisesRegex(checker.Stop,"A/B/C upload client"):
                    checker.audit(backup,app)

    def test_no_embedded_legacy_helper_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            backup,app,rt,bank,digest,content=self.make_fixture(folder)
            (rt/"bboy_dx7_wire_legacy.py").unlink()
            with patch.object(checker.recovery,"verify_backup",return_value=content),\
                 patch.object(checker,"PINS",{"dx7_bass_bank.bin":digest}),\
                 patch.object(checker.installer,"identify",return_value=(app,app,{},{})),\
                 patch.object(checker.installer,"verify",return_value=True),\
                 patch.object(checker.installer.fm813,"runtime",return_value=rt):
                with self.assertRaisesRegex(checker.Stop,"missing its own legacy"):
                    checker.audit(backup,app)

    def test_no_transfers_in_restore_preflight(self):
        src=p.read_text()
        for fragment in ("mido.open_output(","mido.open_input(","subprocess.run(",
                         "fl_erase(","fl_prog(","ota_wire_send(","send_sample(",
                         "send_dx7("):
            self.assertNotIn(fragment,src)

if __name__=="__main__":
    unittest.main()
