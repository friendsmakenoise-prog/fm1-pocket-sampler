"""Test B189 against the known B166->B185 patched full runtime source."""
import ast
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock,patch
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta189_fm822_complete_companion_v1319 as b
import test_beta166_fm821_complete_companion_v1311 as prior
import test_beta179_fm821_readonly_backup as fixture
import bboy_beta189_fm822_packed_reader as reader

class Complete(unittest.TestCase):
    def test_all_known_live_patch_contracts(self):
        for name in b.EXTRA:
            with self.subTest(name=name):
                if name in ("bboy_beta120_banks.py","bboy_projectui.py"):
                    # Full source lives in signed Mac bundle, not repo fixture.
                    continue
                if name==b.ENTRY:
                    b184=b.previous.previous;b183=b184.previous
                    source=(ROOT/"companion"/name).read_text()
                    source=source.replace("import bboy_beta128b_recovery as recovery",b183.IMPORT)
                    source=b.previous.patch_entry(b184.patch_entry(b183.patch_entry(source)))
                elif name in b.old.PATCHED:
                    source=prior.fm821(name)
                else:source=(ROOT/"companion"/name).read_text()
                updated=b.patch(name,source);ast.parse(updated)
                if name in b.LIVE:self.assertIn(b.NEW_ID,updated)
                if name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
                    self.assertIn('"FM-1_821",IDENTITY',updated)
                    self.assertIn('IDENTITY="FM-1_822"',updated)
        self.assertNotEqual(b.SOURCE,b.DEST)
        self.assertEqual(b.DEST.stem,b.DISPLAY)
        for name in b.NEW_FILES:self.assertTrue((ROOT/"companion"/name).is_file())

    def test_exact_drum_asset_before_identity_retarget(self):
        for name in ("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py"):
            with self.subTest(name=name):
                source=prior.fm821(name)
                updated=b.patch(name,source)
                self.assertEqual(updated.count(b.pkg.CANDIDATE),1)
                self.assertEqual(updated.count(b.ASSET),1)
                self.assertNotIn(b.old.FW_NAME,updated)
                self.assertNotIn(b.old.FW_NAME.replace("FM821","FM822"),updated)
                if name=="bboy_beta127_workflow.py":
                    self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM822_FWSC,)",updated)
                    self.assertIn("VERIFIED_FM822_SHA256="+repr(b.SHA),updated)
                with self.assertRaises(RuntimeError):
                    b.patch(name,source.replace(b.old.FW_NAME,"wrong.fwsc"))

    def test_archive_backward_compatible_and_packed_provenance(self):
        name="bboy_beta179_fm821_readonly_backup.py"
        patched=ModuleType("b189_archive_test")
        patched.__file__=str(ROOT/"companion"/name)
        exec(compile(b.patch(name,(ROOT/"companion"/name).read_text()),patched.__file__,"exec"),patched.__dict__)
        fixture.B179ReadonlyBackupTests.setUpClass()
        f=fixture.B179ReadonlyBackupTests();f.setUp()
        try:
            original=f.capture()
            with TemporaryDirectory() as oldroot,TemporaryDirectory() as newroot:
                legacy=fixture.mod.save_snapshot(Path(oldroot),"Old",original)
                self.assertEqual(patched.verify_snapshot(legacy)["device_identity"],"FM-1_821")
                live=dict(original,firmware_identity="FM-1_822",transport_source="device_USB_07_packed_read_only")
                new=patched.save_snapshot(Path(newroot),"New",live)
                meta=patched.verify_snapshot(new)
                self.assertEqual(meta["device_identity"],"FM-1_822")
                self.assertEqual(meta["source"],"device_USB_07_packed_read_only")
                self.assertEqual((legacy/"drums.bbd1").read_bytes(),(new/"drums.bbd1").read_bytes())
                with self.assertRaises(RuntimeError):patched.validate(original)
        finally:f.doCleanups()

    def test_packed_sender_allowlist(self):
        tx=Mock();gate=reader.ReadOnlyTx(tx)
        raw=reader.drum.packet(reader.drum.READ,7,55,31)
        gate.send(SimpleNamespace(type="sysex",data=raw))
        for forged in (raw[:4]+b"\x23"+raw[5:],raw[:-1]+bytes((raw[-1]^1,))):
            with self.assertRaises((RuntimeError,ValueError)):
                gate.send(SimpleNamespace(type="sysex",data=forged))
        self.assertEqual(tx.send.call_count,1)

    def test_wrong_device_never_opens_packed_ports(self):
        ports=SimpleNamespace(inputs=("in",),outputs=("out",))
        with patch.object(reader.archive,"IDENTITY","FM-1_822"), \
             patch.object(reader.usb,"list_ports",return_value=ports), \
             patch.object(reader.usb,"probe_identity",return_value="FM-1_821"), \
             patch.object(reader.usb,"_mido") as midi:
            with self.assertRaisesRegex(RuntimeError,"expected FM822"):
                reader.read_connected("in","out")
            midi.assert_not_called()

if __name__=="__main__":unittest.main()
