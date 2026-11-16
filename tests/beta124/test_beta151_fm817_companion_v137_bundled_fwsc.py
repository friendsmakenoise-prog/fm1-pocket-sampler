"""B151 Mac app-bundled FM817 firmware: offline, no USB/MIDI/device access."""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
import sys
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta151_fm817_companion_v137 as b


def repo_v135(name):
    raw=(ROOT/"companion"/name).read_text(encoding="utf-8")
    if name=="bboy_beta126_drum_ui.py":
        raw=b.prior.prior.patch_file(name,raw)
        raw=b.prior.patch_file(name,raw)
    elif name=="bboy_beta127_workflow.py":
        raw=b.prior.prior.patch_file(name,raw)
    else:
        raise AssertionError("unknown test fixture")
    return raw


class BundledFM817Reference(unittest.TestCase):
    def test_exact_owner_reviewed_fwsc_fingerprint_pinned(self):
        self.assertEqual(b.FW_SHA,
          "d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19")
        self.assertEqual(b.FW_BYTES,699956)
        self.assertEqual(b.FW_DEFAULT.name,b.FW_NAME)
        self.assertIn("beta148_fm817_led_ui_trial",str(b.FW_DEFAULT))
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertNotEqual(b.SOURCE,b.DEST)

    def test_auto_workflow_does_not_reference_documents_git_repo(self):
        raw=repo_v135("bboy_beta127_workflow.py")
        self.assertIn(b.prior.prior.FM817_FW_REL,raw)
        updated=b.patch_workflow(raw)
        ast.parse(updated)
        self.assertIn("VERIFIED_FM817_FWSC=(Path(__file__).resolve().parent/",
                      updated)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM817_FWSC,)",updated)
        self.assertIn(b.FW_SHA,updated)
        self.assertNotIn(b.prior.prior.FM817_FW_REL,updated)
        self.assertIn("plan.firmware_plain(path)",updated)
        self.assertIn("def discover_firmware(explicit=None):",updated)
        self.assertIn("def prepare_wav(",updated)
        self.assertNotIn('FIRMWARE_CANDIDATES=(REPO_ROOT/',updated)

    def test_advanced_drum_ui_defaults_to_exact_bundled_fwsc(self):
        src=repo_v135("bboy_beta126_drum_ui.py")
        self.assertIn('tab.b126_fwsc=tk.StringVar(value="")',src)
        updated=b.patch_advanced_drum(src)
        ast.parse(updated)
        self.assertIn('tab.b126_fwsc=tk.StringVar(value=str(',updated)
        self.assertIn(b.FW_NAME,updated)
        self.assertIn(b.ASSET_DIR,updated)
        self.assertIn("plan.firmware_plain(path)",updated)
        self.assertIn("plan.prepare(tab.b126_fwsc.get()",updated)
        self.assertNotIn('tab.b126_fwsc=tk.StringVar(value="")',updated)

    def test_unaudited_firmware_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.fwsc"
            path.write_bytes(b"NOT FM817 FWSC")
            with self.assertRaisesRegex(b.Stop,"SHA-256/length mismatch"):
                b.verified_firmware(path)
            symlink=Path(tmp)/"other.fwsc"
            symlink.symlink_to(path)
            with self.assertRaisesRegex(b.Stop,"missing or unsafe"):
                b.verified_firmware(symlink)

    def test_exact_digest_is_required_and_parser_is_consulted(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=b"synthetic-only-owner-test"
            path=Path(tmp)/"test.fwsc"
            path.write_bytes(data)
            with (patch.object(b,"FW_SHA",hashlib.sha256(data).hexdigest()),
                  patch.object(b,"FW_BYTES",len(data)),
                  patch.object(b.fw,"parse",return_value=(
                      None,[{"raw":b"X"*b.fw.FLASH}]+[{"raw":b""}]*7)) as parser):
                self.assertEqual(b.verified_firmware(path),data)
                parser.assert_called_once_with(data,"FM-1_817")
            with (patch.object(b,"FW_SHA",hashlib.sha256(data).hexdigest()),
                  patch.object(b,"FW_BYTES",len(data)),
                  patch.object(b.fw,"parse",return_value=(None,[{"raw":b""}]))):
                with self.assertRaisesRegex(b.Stop,"wrapper/member geometry"):
                    b.verified_firmware(path)

    def test_no_implicit_patch_to_any_other_sound_module(self):
        self.assertEqual(b.MODULES,
                         ("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py"))
        script=(ROOT/"scripts/install_beta151_fm817_companion_v137.py").read_text()
        self.assertIn("prior.audit_runtime(rt,changes)",script)
        self.assertIn("prior.audit_runtime(after)",script)
        self.assertIn("need(old==new,",script)
        self.assertIn('asset.parent.mkdir(mode=0o755)',script)
        self.assertIn("prior.prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)",
                      script)
        self.assertIn("os.rename(staged,dest)",script)
        self.assertIn("not dest.exists() and not dest.is_symlink()",script)
        self.assertIn("asset.read_bytes()==firmware_bytes",script)

    def test_installer_no_auto_device_or_firmware_writes(self):
        script=(ROOT/"scripts/install_beta151_fm817_companion_v137.py").read_text()
        for marker in ("mido.open_input(", "mido.open_output(", "usb_write(",
                       "ota_fwrite(", "nor_erase(", "firmware_update(",
                       "M-UPGRADE(", "bboy_usb.probe_identity("):
            self.assertNotIn(marker,script)
        self.assertIn('FM817 reference is inside app',script)
        self.assertIn("except PermissionError as exc:",script)

    def test_workflow_and_app_resource_location_match(self):
        raw=repo_v135("bboy_beta127_workflow.py")
        updated=b.patch_workflow(raw)
        self.assertIn(repr(b.ASSET_DIR),updated)
        self.assertIn(repr(b.FW_NAME),updated)
        # Real full-app runtime detection requires an installed .app.
        # Unit tests must not assume the new 1.3.7 destination exists.
        with patch.object(b,"runtime",
                          return_value=Path("/tmp/fixture.app/Contents/Resources")):
            self.assertEqual(b.resource_path(b.DEST).name,b.FW_NAME)
            self.assertEqual(b.resource_path(b.DEST).parent.name,b.ASSET_DIR)


if __name__=="__main__":
    unittest.main()
