"""Exact-source and product-identity verification for 790 HOME LOAD amend."""
import sys,unittest,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta901_stagev_controls as v
import beta902_stagew_controls as w
class StageW(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.original=zlib.decompress((ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib').read_bytes()).decode()
  cls.stagev=v.patch_main(cls.original)
 def test_pinned_785_reverse(self):
  self.assertEqual(v.shadow_main(self.stagev),self.original)
 def test_790_footer_only(self):
  promoted=w.promote(self.stagev)
  self.assertEqual(w.demote(promoted),self.stagev)
  self.assertEqual(promoted.count('LOAD FAILED'),1)
  self.assertEqual(promoted.count('FLASH LOADED'),1)
 def test_write_gate_unchanged(self):
  self.assertEqual(w.promote(self.stagev).count(w.LEGACY_FLASH_GATE),1)
 def test_rejects_unexpected_stagev_source(self):
  with self.assertRaises(ValueError):w.promote(self.stagev.replace(w.OLD_LABEL,''))
 def test_rejects_widened_ota_gate(self):
  with self.assertRaises(ValueError):w.promote(self.stagev.replace(w.LEGACY_FLASH_GATE,w.STAGEU_FLASH_GATE))
 def test_bridge_load_priority(self):
  bridge=(ROOT/'hardware/ac791n/project/bbt_persistence_bridge.c').read_text()
  self.assertIn('BB790 FLASH LOAD ALWAYS STORAGE 790',bridge)
  self.assertNotIn('if(!bb71_record_valid &&',bridge)
  self.assertIn('bb71_record_valid=0u;bb71_record_size=0u;',bridge)
 def test_no_additional_song_buffer(self):
  bridge=(ROOT/'hardware/ac791n/project/bbt_persistence_bridge.c').read_text()
  self.assertIn('bb71_record,BB721_WIRE_CAP,&stored',bridge)
  self.assertIn('bbp2_rehydrate_inplace(bb71_record,stored',bridge)
if __name__=='__main__':unittest.main()
