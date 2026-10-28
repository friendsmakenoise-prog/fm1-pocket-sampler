"""Pin each Companion patch to the tested 0.14.32 Lean50 source fixture."""
import unittest,importlib.util,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path)
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 return mod
class Companion790(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.phase=load('fm785_phaseo',ROOT/'scripts/install-companion-lean50-fm785.py')
  cls.next=load('fm790_patch',ROOT/'scripts/install-companion-fm790.py')
 def test_all_files_match_previous_pinned(self):
  for name,pin in self.next.EXPECTED.items():
   with self.subTest(file=name):
    previous=self.phase.PATCHERS.get(name,lambda s:s)( (ROOT/'tests/fixtures/companion_v1431'/name).read_text('utf-8'))
    self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(),pin)
    compile(self.next.patched(name,previous),name,'exec')
 def test_allowlist_exact_and_50_preset_gate(self):
  prev=(ROOT/'tests/fixtures/companion_v1431/bboy_fxproject_783.py').read_text()
  s=self.next.patched('bboy_fxproject_783.py',self.phase.patch_fx(prev))
  self.assertIn("'FM-1_790'",s)
  self.assertIn("if firmware in ('FM-1_785', 'FM-1_790')",s)
  self.assertNotIn("if firmware == 'FM-1_785'",s)
 def test_unknown_companion_revision_rejected(self):
  original=self.phase.patch_fx((ROOT/'tests/fixtures/companion_v1431/bboy_fxproject_783.py').read_text())
  with self.assertRaises(ValueError):self.next.patched('bboy_fxproject_783.py',original.replace('FM785_LEAN50_EXACT_SOURCE_V1','unknown'))
if __name__=='__main__':unittest.main()
