"""BK11L packaging invariants; no connection to instrument or firmware uploader."""
from __future__ import annotations
import importlib.util,sys,hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
MODULE=ROOT/'scripts/stagebk11l_fm810_candidate.py'
spec=importlib.util.spec_from_file_location('stagebk11l_fm810_candidate',MODULE)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
class BK11L(unittest.TestCase):
 def test_reference_fingerprint_pinned(self):
  self.assertEqual(m.PIN_FM808,'6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e')
  self.assertEqual(m.NEW,'FM-1_810')
 def test_distinct_rom_only_identity(self):
  self.assertNotEqual(m.NEW,'FM-1_809')
  self.assertIn('NOR_DX7_REVIEW_ONLY_DO_NOT_FLASH',m.NAME)
 def test_source_does_not_flash_or_connect(self):
  s=MODULE.read_text()
  self.assertNotIn('import mido',s)
  self.assertNotIn('subprocess',s)
  self.assertNotIn('os.system(',s)
  self.assertIn('flash_permission\':False',s)
  self.assertIn('external updater may erase A/B/C',s)
 def test_strict_cli_gate(self):
  # build() is not entered without explicit --package-review-only.
  self.assertIn("need(a.package_review_only",MODULE.read_text())
 def test_no_missing_fm808_source(self):
  p=ROOT/m.BASE/'StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c'
  if not p.exists():self.skipTest('FM808 local generated source not installed')
  self.assertEqual(m.sha(p.read_bytes()),m.PIN_BASE_SOURCE)
 def test_real_wrapper_package_geometry_fixture(self):
  """In-memory only: fabricate a linked-identity placeholder in FM808 itself."""
  ref=ROOT/m.BASE/m.PARENT
  if not ref.exists():self.skipTest('pinned FM808 .fwsc not available')
  sys.path.insert(0,str(ROOT/'scripts'))
  import stageaz_fwsc as f
  import stagebe_package as be
  raw=ref.read_bytes()
  self.assertEqual(m.sha(raw),m.PIN_FM808)
  _,rows=f.parse(raw,m.OLD)
  plain=f.decrypt_flash(rows[0]['raw'])
  old=plain[be.APP:be.APP+346256]
  self.assertEqual(old.count(b'FM-1_808'),2)
  mockapp=old.replace(b'FM-1_808',b'FM-1_994')
  out=m.make(ROOT,raw,mockapp,fixture=True)
  _,newrows=f.parse(out,m.NEW)
  after=f.decrypt_flash(newrows[0]['raw'])
  self.assertEqual(plain[:0x4000],after[:0x4000])
  self.assertEqual(plain[be.CFG:],after[be.CFG:])
  self.assertEqual([p['raw'] for p in rows[1:]],[p['raw'] for p in newrows[1:]])
  self.assertEqual(after[be.APP:be.APP+346256].count(b'FM-1_810'),2)
  self.assertNotEqual(out,raw)
 def test_wrong_parent_rejected(self):
  ref=ROOT/m.BASE/m.PARENT
  if not ref.exists():self.skipTest('pinned FM808 FWSC not installed')
  blob=bytearray(ref.read_bytes());blob[120]^=1
  with self.assertRaises(m.Stop):m.make(ROOT,bytes(blob),b'\x04\x81\x80\x00'+b'FM-1_994'*2,fixture=True)
 def test_physical_service_retains_foreign_data_gate(self):
  p=ROOT/'hardware/ac791n/project/bk11k_firmware_service.c'
  if not p.exists():self.skipTest('BK11K not installed')
  service=p.read_text()
  self.assertIn('state=bk11k_region_state();',service)
  self.assertIn('state>=0',service)
  self.assertIn('bk11j_runtime.backup_proven',service)
  self.assertIn('BB430_BTN_HOME',service)
 def test_physical_bounds_exact(self):
  p=ROOT/'hardware/ac791n/project/bk11k_nor_hal.c'
  if not p.exists():self.skipTest('BK11K not installed')
  src=p.read_text()
  self.assertIn('#define BK11K_BASE 0x000D9000u',src)
  self.assertIn('#define BK11K_END  0x000DB000u',src)
  self.assertIn('FL_IN(addr,4096u,BK11K_BASE,BK11K_END)',src)
if __name__=='__main__':unittest.main()
