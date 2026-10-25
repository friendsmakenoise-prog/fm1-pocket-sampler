"""FM-1_775 Companion v0.14.28 compatibility; no device access."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import unittest, plistlib
import bboy_projectsync as ps
import bboy_firmware14 as builder
import bboy_usb
R=Path(__file__).resolve().parent
RES=R.parent

class FM775Acceptance(unittest.TestCase):
    def test_775_latest_identity(self):
        self.assertEqual(ps.ID,'FM-1_778')
    def test_775_and_774_both_supported(self):
        self.assertIn('FM-1_775',ps.SUPPORTED)
        self.assertIn('FM-1_774',ps.SUPPORTED)
    def test_all_supported_unique(self):
        self.assertEqual(len(set(ps.SUPPORTED)),len(ps.SUPPORTED))
    def test_779_not_automatically_allowed(self):
        self.assertNotIn('FM-1_779',ps.SUPPORTED)
    def test_775_identity_passes_port_validation(self):
        with patch('bboy_usb._mido',return_value=object()),patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])),patch('bboy_usb.probe_identity',return_value='FM-1_775'):
            _,v=ps._open('IN','OUT')
            self.assertEqual(v,'FM-1_775')
    def test_779_rejected(self):
        with patch('bboy_usb._mido',return_value=object()),patch('bboy_usb.list_ports',return_value=SimpleNamespace(inputs=['IN'],outputs=['OUT'])),patch('bboy_usb.probe_identity',return_value='FM-1_779'):
            with self.assertRaisesRegex(RuntimeError,'STOP: needs'):
                ps._open('IN','OUT')
    def test_project_format_remains_7616_32(self):
        self.assertEqual((ps.PREFIX,ps.CHUNK,ps.LIMIT),(bytes((0x7d,0x42,0x42,1)),32,7616))
    def test_sample_builder_remains_pinned_to_773_774(self):
        self.assertEqual(builder.BASE_ID,'FM-1_773')
        self.assertEqual((builder.NEXT_MIN,builder.NEXT_MAX),(774,774))
    def test_sample_builder_rejects_775_as_base(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as t:
            with self.assertRaises(ValueError):builder.candidate_id('FM-1_775',t)
    def test_persisted_775_firmware_not_silently_downgraded(self):
        from tempfile import TemporaryDirectory
        import json
        from bboy_fwui13 import FirmwareTab
        with TemporaryDirectory() as d:
            tab=object.__new__(FirmwareTab)
            tab.config=Path(d)/'state.json'
            tab.config.write_text(json.dumps({'device_confirmed_id':'FM-1_775'}))
            self.assertEqual(tab._load_identity(),'FM-1_775')
            self.assertRaises(ValueError,builder.candidate_id,tab._load_identity(),d)

    def test_native_version_and_music_ui(self):
        self.assertEqual(plistlib.loads((RES/'NativeInfo.plist').read_bytes())['CFBundleShortVersionString'],'0.14.29')
        self.assertIn('775',(R/'bboy_projectui.py').read_text())

if __name__=='__main__': unittest.main()
