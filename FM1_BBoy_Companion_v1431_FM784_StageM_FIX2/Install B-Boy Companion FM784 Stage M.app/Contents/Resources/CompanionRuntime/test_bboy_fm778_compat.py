"""FM-1_778 acceptance; read-only tests; no hardware access."""
import unittest, plistlib, json, hashlib
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import bboy_projectsync as ps
import bboy_firmware14 as builder
from bboy_fwui13 import FirmwareTab
import bboy_usb
R=Path(__file__).resolve().parent
RES=R.parent
ROOT=RES.parent.parent.parent.parent

class FM778Acceptance(unittest.TestCase):
    def test_latest_identity(self): self.assertEqual(ps.ID,'FM-1_778')
    def test_previous_versions_preserved(self):
        self.assertEqual(ps.SUPPORTED,tuple(f'FM-1_{n}' for n in range(751,779)))
    def test_777_previous_version_still_supported(self):
        self.assertIn('FM-1_777',ps.SUPPORTED)
    def test_compiler_base_cannot_use_current_firmware(self):
        self.assertNotEqual(builder.BASE_ID,ps.ID)
    def test_supported_unique(self): self.assertEqual(len(ps.SUPPORTED),len(set(ps.SUPPORTED)))
    def test_fwui_recognizes_778(self):
        import inspect,bboy_fwui13
        self.assertIn("'FM-1_778'",inspect.getsource(bboy_fwui13.FirmwareTab._load_identity))
    def test_latest_midi_identity_accepted(self):
        with patch('bboy_usb._mido',return_value=object()), patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])), patch('bboy_usb.probe_identity',return_value='FM-1_778'):
            _,fw=ps._open('IN','OUT');self.assertEqual(fw,'FM-1_778')
    def test_future_identity_not_in_allowlist(self): self.assertNotIn('FM-1_779',ps.SUPPORTED)
    def test_779_midi_identity_rejected(self):
        with patch('bboy_usb._mido',return_value=object()), patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])), patch('bboy_usb.probe_identity',return_value='FM-1_779'):
            with self.assertRaisesRegex(RuntimeError,'STOP: needs'):ps._open('IN','OUT')
    def test_project_transfer_constants_same(self):
        self.assertEqual((ps.PREFIX,ps.CHUNK,ps.LIMIT),(bytes((0x7d,0x42,0x42,1)),32,7616))
    def test_8_section_projects_778_allowed(self):
        class Midi:
            def iter_pending(self):return iter(())
            def open_input(self,_): return self
            def open_output(self,_):return self
            def __enter__(self):return self
            def __exit__(self,*a): return False
        with patch.object(ps,'parse_bbp1',return_value={'sections':[0]*8,'bank_sha256':'a1'*32}),patch.object(ps,'_open',return_value=(Midi(),'FM-1_778')),patch.object(ps,'_upload') as upload:
            ps.send_to_device('IN','OUT',b'fake')
            upload.assert_called_once()
    def test_sample_compiler_still_pinned(self):
        self.assertEqual((builder.BASE_ID,builder.NEXT_MIN,builder.NEXT_MAX),('FM-1_773',774,774))
    def test_compiler_rejects_778(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError): builder.candidate_id('FM-1_778',d)
    def test_saved_778_identity_accepted(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            tab=object.__new__(FirmwareTab)
            tab.config=Path(d)/'state.json'
            tab.config.write_text(json.dumps({'device_confirmed_id':'FM-1_778'}))
            self.assertEqual(tab._load_identity(),'FM-1_778')
    def test_native_installer_version(self):
        self.assertEqual(plistlib.loads((RES/'NativeInfo.plist').read_bytes())['CFBundleShortVersionString'],'0.14.29')
        self.assertEqual(plistlib.loads((RES.parent/'Info.plist').read_bytes())['CFBundleShortVersionString'],'0.14.29')
    def test_companion_ui_version(self): self.assertIn('Companion 0.14.29',(R/'bboy_companion.py').read_text())
    def test_project_ui_includes_778(self): self.assertIn('774/775/776/777/778',(R/'bboy_projectui.py').read_text())
    def test_no_direct_flash_code_in_sync(self): self.assertFalse(hasattr(ps,'flash_device'))

if __name__=='__main__':unittest.main()
