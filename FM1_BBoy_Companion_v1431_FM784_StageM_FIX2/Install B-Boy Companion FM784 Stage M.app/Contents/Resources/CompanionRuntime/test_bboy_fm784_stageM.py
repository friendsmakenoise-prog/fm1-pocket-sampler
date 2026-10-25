#!/usr/bin/env python3
"""Offline FM784 Stage M Companion verify. NO DEVICE, MIDI, USB, NOR, firmware writes."""
from pathlib import Path
import hashlib
import plistlib
import sys
import unittest
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bboy_fxproject_783 as fx
import bboy_projectsync as sync
import bboy_projectfile as archive
import test_bboy_fm783_fxsync as previous

class StageMCompatibility(unittest.TestCase):
    def test_firmware_versions_exact(self):
        wanted=tuple('FM-1_%03d'%n for n in range(751,779))+('FM-1_783','FM-1_784')
        self.assertEqual(fx.SUPPORTED_FIRMWARE,wanted)
        self.assertEqual(sync.SUPPORTED,wanted)
        self.assertTrue('FM784_STAGE_M_ALLOWLIST_V1' in (HERE/'bboy_fxproject_783.py').read_text())
        for bad in ['FM-1_779','FM-1_780','FM-1_781','FM-1_782','FM-1_785','FM-1_999']:
            self.assertNotIn(bad,wanted)

    def test_legacy_and_fx_targets(self):
        full=sync.parse_bbp1(previous.record())
        legacy=sync.parse_bbp1(previous.record(36))
        for target in ('FM-1_783','FM-1_784'):
            fx.validate_target(target,full)
            fx.validate_target(target,legacy)
        for target in ('FM-1_751','FM-1_752','FM-1_778','FM-1_782','FM-1_785'):
            with self.assertRaises(ValueError):fx.validate_target(target,full)
        fx.validate_target('FM-1_778',legacy)
        with self.assertRaisesRegex(ValueError,'8-section'):fx.validate_target('FM-1_751',legacy)

    def test_project_integrity_unchanged(self):
        import tempfile
        raw=previous.record()
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'song.bboyproj'
            meta=archive.save_file(path,raw)
            back,manifest=archive.open_file(path)
            self.assertEqual(back,raw)
            self.assertEqual(hashlib.sha256(back).hexdigest(),hashlib.sha256(raw).hexdigest())
            self.assertTrue(manifest['fx_snapshot']['in_bbp1'])
            self.assertEqual(manifest['fx_snapshot']['section_bytes'],78)
            with self.assertRaises(FileExistsError):archive.save_file(path,raw)

    def test_flash_untouched_project_transfer_contract(self):
        self.assertEqual(sync.PREFIX,b'\x7dBB\x01')
        self.assertEqual((sync.CHUNK,sync.LIMIT),(32,7616))
        source=(HERE/'bboy_projectsync.py').read_text()
        self.assertIn('fx783.validate_target(fw,info)  # STOP before opening MIDI/upload BEGIN',source)
        self.assertIn('if installed!=bank:raise ValueError',source)
        self.assertIn('if crc!=expected:raise ValueError',source)
        self.assertNotIn('flash_erase(',source)
        self.assertNotIn('flash_write(',source)

    def test_incompatible_target_fails_before_usb_begin(self):
        with patch.object(sync,'_open',return_value=(object(),'FM-1_782')):
            with self.assertRaisesRegex(ValueError,'unaudited'):
                sync.send_to_device('IN','OUT',previous.record())

    def test_source_contract_manifest(self):
        manifest=HERE/'FM784_StageM_source_contract.json'
        details=__import__('json').loads(manifest.read_text())
        for name,wanted in details['patched_sha256'].items():
            self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(),wanted)
        for name,wanted in details['unchanged_sha256'].items():
            self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(),wanted)
        info=plistlib.loads((HERE.parent/'NativeInfo.plist').read_bytes())
        self.assertEqual(info['CFBundleIdentifier'],'org.bboy.fm1.companion.fm784stagem')
        self.assertEqual(info['CFBundleShortVersionString'],'0.14.31')

if __name__=='__main__':
    unittest.main(verbosity=2)
