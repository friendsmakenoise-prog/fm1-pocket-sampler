import sys,unittest,zlib,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta899_staget_controls as ctl
class TestStageT(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.parent=zlib.decompress((ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib').read_bytes()).decode()
 def test_parent_pin(self):self.assertEqual(ctl.sha(self.parent),ctl.OLD_MAIN_SHA)
 def test_patch_exact_reversibility(self):
  changed=ctl.patch_main(self.parent)
  self.assertEqual(ctl.shadow_main(changed),self.parent)
  self.assertIn('bbp2_compact.c',changed)
  self.assertNotIn('#include "bbn_journal.c"',changed)
 def test_main_hooks(self):
  patched=ctl.patch_main(self.parent)
  self.assertIn('bb785_save_after_snapshot()',patched)
  self.assertIn('bb785_load_or_restore(notes)',patched)
 def test_unsafe_storage_disabled(self):
  bridge=(ROOT/'hardware/ac791n/project/bbt_persistence_bridge.c').read_text()
  self.assertIn('volatile bb787_io_t bb787_io = { 0, 0, 0 }',bridge)
  self.assertIn('#error "STOP: physical storage requires proof',bridge)
  self.assertNotIn('syscfg_write(',bridge)
  self.assertNotIn('fl_erase4k_ram',bridge)
 def test_inplace_restore_wired(self):
  bridge=(ROOT/'hardware/ac791n/project/bbt_persistence_bridge.c').read_text()
  self.assertIn('bbp2_encode_sections(',bridge)
  self.assertIn('bbp2_rehydrate_inplace(',bridge)
  self.assertIn('bb71_restore_snapshot(notes)',bridge)
 def test_minimal_codec(self):
  src=(ROOT/'hardware/ac791n/project/bbp2_compact.c').read_text()
  self.assertIn('#ifndef BBP2_EMBEDDED_MINIMAL',src)
  self.assertIn('bbp2_decode_to_sections(',src)
if __name__=='__main__':unittest.main()
