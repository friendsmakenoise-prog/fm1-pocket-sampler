"""Stage AG local tests. Standard-library only. Does not connect to device."""
from __future__ import annotations
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_phrase_vault as ag

class VaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build=ROOT/'hardware/ac791n/build'
        cls.bundle=build/'Beta903_FM791_BBX1_Receiver_Review_Bundle.zip'
        cls.bundle792=build/'Beta904_FM792_Voice_Dedup_Review_Bundle.zip'
        if not cls.bundle.exists():
            raise AssertionError('STOP: exact FM-1_791 review bundle required in hardware/ac791n/build/')
        cls.record=ag.load_review_bundle(cls.bundle)

    def test_rom_assets_exact(self):
        r=self.record
        self.assertEqual(r['version'],'FM-1_791')
        self.assertEqual(ag.digest(b''.join(r['samples'][c] for c in 'ABC')),ag.BANK_SHA)
        self.assertEqual([len(r['samples'][c]) for c in 'ABC'],[76800]*3)
        self.assertEqual(r['positions']['B']-r['positions']['A'],ag.FRAMES)
        self.assertEqual(r['positions']['C']-r['positions']['B'],ag.FRAMES)

    def test_geometry_denies_direct_erase(self):
        g=ag.geometry(self.record)
        self.assertFalse(g['direct_in_place_hot_swap_safe'])
        self.assertFalse(g['sample_flash_write_enabled'])
        for ch in 'ABC':
            self.assertFalse(g['layout'][ch]['safe_to_erase_in_place'])
            self.assertGreater(g['layout'][ch]['bytes_before_audio_in_erase_window'],0)
        self.assertIn('A',g['layout']['B']['neighbouring_audio_damaged_by_direct_erase'])
        self.assertIn('C',g['layout']['B']['neighbouring_audio_damaged_by_direct_erase'])

    def test_backup_audio_only_and_restore(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);vault=d/'test.bbcrate';out=d/'restore'
            manifest=ag.create_vault(self.record,vault)
            self.assertFalse(manifest['project_export_attached'])
            self.assertFalse(manifest['complete_current_device_project_proven'])
            self.assertEqual(ag.verify_vault(vault)['sample_bank_sha256'],ag.BANK_SHA)
            ag.restore_local(vault,out)
            for ch in 'ABC':
                self.assertEqual((out/f'{ch}.ulaw').read_bytes(),self.record['samples'][ch])
            with self.assertRaises(ValueError):ag.create_vault(self.record,vault)
            with self.assertRaises(ValueError):ag.restore_local(vault,out)

    def test_backup_with_user_supplied_project_does_not_claim_live_verification(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);p=d/'Companion-export.bbp';p.write_bytes(b'BBP2'+bytes(range(256)))
            v=d/'mixed.bbcrate';m=ag.create_vault(self.record,v,p)
            self.assertTrue(m['project_export_attached'])
            self.assertFalse(m['current_device_project_readback_verified'])
            self.assertFalse(m['complete_current_device_project_proven'])
            out=d/'unpacked';ag.restore_local(v,out)
            self.assertEqual((out/'companion_project_export.bin').read_bytes(),p.read_bytes())

    def test_tampered_archive_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);v=d/'good.bbcrate';ag.create_vault(self.record,v)
            with zipfile.ZipFile(v) as z:
                contents={name:z.read(name) for name in z.namelist()}
            a=bytearray(contents['samples/A.ulaw']);a[9]^=1;contents['samples/A.ulaw']=bytes(a)
            bad=d/'bad.bbcrate'
            with zipfile.ZipFile(bad,'w',zipfile.ZIP_DEFLATED) as z:
                for name,blob in contents.items():z.writestr(name,blob)
            with self.assertRaisesRegex(ValueError,'corrupted sample A'):ag.verify_vault(bad)

    def test_wrong_firmware_hash_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            bad=Path(t)/'wrong.zip'
            with zipfile.ZipFile(self.bundle) as z:
                with zipfile.ZipFile(bad,'w',zipfile.ZIP_DEFLATED) as out:
                    for name in z.namelist():
                        if name.endswith('.fwsc'):out.writestr(name,b'UNVERIFIED')
                        else:out.writestr(name,z.read(name))
            with self.assertRaisesRegex(ValueError,'firmware hash'):ag.load_review_bundle(bad)

    def test_elf_bad_header_rejected(self):
        with self.assertRaisesRegex(ValueError,'ELF32'):ag.elf_rom_samples(b'random bytes')

    def test_future_swap_policy(self):
        f=ag.future_swap_policy
        self.assertFalse(f('phrase',True,True,False)[0])
        self.assertFalse(f('drum',True,True,False)[0])
        self.assertFalse(f('phrase',False,True,True)[0])
        self.assertFalse(f('phrase',True,False,True)[0])
        self.assertTrue(f('phrase',True,True,True)[0])
        self.assertTrue(f('drum',False,False,True)[0])
        self.assertFalse(f('bass',True,True,True)[0])

    def test_fm792_still_same_rom_if_bundle_available(self):
        if not self.bundle792.exists():self.skipTest('FM792 optional bundle absent')
        newer=ag.load_review_bundle(self.bundle792)
        self.assertEqual(newer['version'],'FM-1_792')
        self.assertEqual([newer['samples'][c] for c in 'ABC'],
                         [self.record['samples'][c] for c in 'ABC'])
        self.assertFalse(ag.geometry(newer)['direct_in_place_hot_swap_safe'])

if __name__=='__main__':unittest.main()
