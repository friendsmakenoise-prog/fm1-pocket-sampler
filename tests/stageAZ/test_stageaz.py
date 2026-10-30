#!/usr/bin/env python3
"""Offline geometry, known audio carry, and fail-closed auth mutation tests."""
from pathlib import Path
import sys,hashlib,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import stageaz_build as b
import stageaz_package as pkg
import stageaz_fwsc as fmt
from stageaz_verify_audio import audio_by_name
REF=ROOT/'hardware/ac791n/reference'

class TestAZ(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.fw=(REF/'FM793_verified_image.fwsc').read_bytes()
  cls.src=(REF/'FM793_verified_source.c').read_text()
  _,rs=fmt.parse(cls.fw,'FM-1_793')
  cls.parent=fmt.decrypt_flash(rs[0]['raw'])
  cls.blob=cls.parent[0x4120:0x920dc]
  cls.sources=audio_by_name(REF/'FM793_verified_source.c')
 def test_source_pin(self):
  self.assertEqual(b.sha(self.src.encode()),b.REF_SRC_SHA)
  self.assertIn('stageaz_bbx_receipt_service.c',b.transform(self.src))
  self.assertIn('stageaz_bbu_flash_locked.c',b.transform(self.src))
  self.assertIn('boot_recovery_requested()',b.transform(self.src))
 def test_no_oem_write(self):
  lock=(ROOT/'hardware/ac791n/project/stageaz_bbu_flash_locked.c').read_text()
  self.assertIn('write_approved=0u',lock)
  self.assertIn('return -1;',lock)
  self.assertNotIn('fl_prog_ram',lock)
  self.assertNotIn('fl_erase4k_ram',lock)
 def test_protocol_guards(self):
  p=(ROOT/'hardware/ac791n/project/stageaz_bbx_receipt_core.c').read_text()
  self.assertIn('slot>2u',p)
  self.assertIn('s->slot!=slot',p)
  self.assertIn('s->slot=slot',p)
  self.assertIn('BBX_R_LOCKED',p)
  self.assertNotIn('fl_prog',p)
 def test_legacy_geometry(self):
  rows=pkg.section_rows(self.parent)
  self.assertEqual(rows['area']['length'],pkg.AREA_LEN)
  self.assertEqual(rows['app']['length'],pkg.APP_LEN)
  self.assertEqual(rows['cfg']['offset']+0x4000,pkg.CFG)
  self.assertEqual(rows['vm']['offset'],0x93000)
 def test_audio_carry_shas(self):
  for k,(off,digest) in pkg.CARRIED.items():
   sound=self.blob[off:off+76800]
   self.assertEqual(hashlib.sha256(sound).hexdigest(),digest)
   self.assertNotEqual(self.sources[k],sound) # critical post-link carry
 def test_actual_compiled_audio_carry(self):
  compiled=(REF/'FM793_original_linked_app.bin').read_bytes()
  self.assertEqual(hashlib.sha256(compiled).hexdigest(),'edf5f0252def8096954655dda01ffc0bd7470e261097d204e88a9c513051e2ee')
  carried=pkg.carry_original_audio(self.parent,compiled)
  for k,(off,digest) in pkg.CARRIED.items():
   audio=self.blob[off:off+76800]
   self.assertEqual(hashlib.sha256(audio).hexdigest(),digest)
   self.assertEqual(carried.count(audio),1)
 def test_package_fixture(self):
  old_trim=self.blob.rstrip(b'\xff')
  test,m=pkg.make(self.fw,old_trim,fixture=True)
  self.assertEqual(m['app_area_length_original_and_candidate'],pkg.AREA_LEN)
  self.assertTrue(m['original_A_B_C_audio_bit_exact_once_each'])
  _,r=fmt.parse(test,'FM-1_803')
  plain=fmt.decrypt_flash(r[0]['raw'])
  self.assertEqual(plain[pkg.CFG:],self.parent[pkg.CFG:])
  self.assertEqual(plain[:0x4000],self.parent[:0x4000])
  self.assertEqual(fmt.jlfs(plain,0x4020)['length'],pkg.APP_LEN)
 def test_fail_closed_parent_mutation(self):
  bad=bytearray(self.fw);bad[2000]^=1
  with self.assertRaises(Exception):pkg.make(bytes(bad),self.blob.rstrip(b'\xff'),fixture=True)
 def test_fail_closed_bad_app(self):
  with self.assertRaises(Exception):pkg.make(self.fw,b'\0'*100,fixture=True)
 def test_source_mutation(self):
  with self.assertRaises(Exception):b.transform(self.src+'\n// malicious changed source\n')

if __name__=='__main__':unittest.main(verbosity=2)
