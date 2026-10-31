#!/usr/bin/env python3
"""Fast host gates; no USB, no firmware writing, no device access."""
from __future__ import annotations
import hashlib,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import stagebe_build as build
import stageaz_build as az
import stagebe_package as pkg
import stageaz_fwsc as fwsc

class TestBE(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.src=(ROOT/'hardware/ac791n/reference/FM793_verified_source.c').read_text()
  cls.parent=(ROOT/'hardware/ac791n/reference/FM793_verified_image.fwsc').read_bytes()
 def test_exact_ancestor_and_preservation(self):
  transformed=build.transform(self.src)
  self.assertEqual(transformed.count('#include "stageaz_bbx_receipt_service.c"'),1)
  self.assertEqual(transformed.count('#include "stagebe_project_journal.c"'),1)
  self.assertEqual(transformed.count('#include "stagebe_bbu_flash_adapter.c"'),1)
  self.assertNotIn('#include "bbu_flash_adapter.c"',transformed)
  self.assertIn('if (boot_recovery_requested())',transformed)
  self.assertIn('bb785_save_after_snapshot()',transformed)
  self.assertIn('bb785_load_or_restore(',transformed)
  for slot in 'ABC':
   self.assertEqual(transformed.count('BB420_SOURCE_'+slot+'[BB_CHOP_BREAK_FRAMES]'),1)
 def test_only_intentional_differences_from_fm803_source(self):
  parent=az.transform(self.src)
  updated=build.transform(self.src)
  self.assertEqual(
   updated.replace('#include "stagebe_project_journal.c"', '#include "bbu_sector_journal.c"')
          .replace('#include "stagebe_bbu_flash_adapter.c"', '#include "stageaz_bbu_flash_locked.c"'),
   parent)
 def test_unmodified_receipt_sources(self):
  pinned={'stageaz_bbx_receipt_core.c':'f09f5fd62f3b22d981e5ea5bda929179350661f71fb010d381aed9c862450534',
          'stageaz_bbx_receipt_service.c':'1de4390c8379b61769d49f313729552ddffedffdca2f4c1e5251fc21b0f16bc9'}
  for p,digest in pinned.items():
   self.assertEqual(hashlib.sha256((ROOT/'hardware/ac791n/project'/p).read_bytes()).hexdigest(),digest)
 def test_bounded_flash_adapter(self):
  s=(ROOT/'hardware/ac791n/project/stagebe_bbu_flash_adapter.c').read_text()
  self.assertIn('BBU_BASE != 0x00097000u || BBU_END != 0x0009B000u',s)
  self.assertEqual(s.count('FL_IN(off,4096u,BBU_BASE,BBU_END)'),1)
  self.assertGreaterEqual(s.count('FL_IN(off,n,BBU_BASE,BBU_END)'),2)
  self.assertNotIn('0x000A0000u',s)
  self.assertIn('io.write_approved=1u',s)
 def test_fwsc_geometry_and_exact_abc_audio(self):
  old,pieces=fwsc.parse(self.parent,'FM-1_793')
  plain=fwsc.decrypt_flash(pieces[0]['raw'])
  desc=pkg.section_rows(plain)
  self.assertEqual(desc['cfg']['offset']+0x4000,0x920dc)
  self.assertEqual(desc['vm']['offset'],0x93000)
  self.assertEqual(desc['app']['length'],pkg.APP_LEN)
  for label,(off,digest) in pkg.CARRIED.items():
   self.assertEqual(hashlib.sha256(plain[pkg.APP+off:pkg.APP+off+76800]).hexdigest(),digest,label)
 def test_fail_closed_source_mutation(self):
  with self.assertRaises(RuntimeError):build.transform(self.src+'\n/* unexpected edit */')
 def test_fwsc_packager_fixture_keeps_protected_bytes(self):
  _,parts=fwsc.parse(self.parent,'FM-1_793')
  original=fwsc.decrypt_flash(parts[0]['raw'])
  candidate,report=pkg.make(self.parent,original[pkg.APP:pkg.CFG].rstrip(b'\xff'),fixture=True)
  _,items=fwsc.parse(candidate,'FM-1_804')
  new=fwsc.decrypt_flash(items[0]['raw'])
  self.assertEqual(new[pkg.CFG:],original[pkg.CFG:])
  self.assertEqual(new[:0x4000],original[:0x4000])
  self.assertEqual(report['original_A_B_C_audio_bit_exact_once_each'],True)

if __name__=='__main__':unittest.main(verbosity=2)
