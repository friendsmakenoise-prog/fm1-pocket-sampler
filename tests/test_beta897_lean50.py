"""Offline Lean50 tests with pinned, self-contained exact source fixtures.

No intermediate build bundle required; no USB, device or flash access.
"""
import importlib.util, unittest, zlib, hashlib, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / 'hardware/ac791n/tools/beta897_lean50_controls.py'
spec = importlib.util.spec_from_file_location('bb_lean50', CODE)
ctrl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ctrl)
FIXTURE_DIR = ROOT / 'tests/fixtures'
SOURCES = {'bboy_beta43.c':'beta897_fm785_main.c.zlib',
           'bb71_stage_d.c':'beta897_fm785_fx.c.zlib'}

def baseline(name, expected):
    path=FIXTURE_DIR / SOURCES[name]
    if not path.is_file():
        raise AssertionError('Missing pinned standalone Lean50 fixture: '+str(path))
    raw=zlib.decompress(path.read_bytes()).decode('utf-8')
    if ctrl.sha(raw)!=expected:
        raise AssertionError('STOP: original '+name+' source SHA changed')
    return raw

class Lean50Tests(unittest.TestCase):
    def test_bank_selection(self):
        self.assertEqual(len(ctrl.KEEP),50)
        self.assertEqual(len(set(ctrl.KEEP)),50)
        self.assertEqual(ctrl.KEEP[:4],(0,1,2,3))
        self.assertIn(34,ctrl.KEEP)
        self.assertIn(115,ctrl.KEEP)
        self.assertNotIn(127,ctrl.KEEP)

    def test_pinned_main_and_reverse(self):
        original=baseline('bboy_beta43.c',ctrl.BASE_MAIN_SHA)
        lean=ctrl.patch_main(original)
        self.assertEqual(ctrl.sha(lean),ctrl.TARGET_MAIN_SHA)
        self.assertEqual(ctrl.shadow_main_with_original(lean,original),original)
        self.assertIn('BB54_COMPACT_COUNT 50u',lean)
        self.assertNotIn('BB54_PACKED[BB54_FACTORY_COUNT][128]',lean)
        self.assertIn('bb54_slot_for_index(idx)==BB54_NO_SLOT',lean)
        self.assertIn('bb54_slot_for_index(bb46_factory_index)',lean)
        self.assertNotIn('bb691_fm_edits[128u]',lean)
        self.assertNotIn('bb691_fm_dirty[128u]',lean)

    def test_pinned_fx_source(self):
        original=baseline('bb71_stage_d.c',ctrl.BASE_FX_SHA)
        lean=ctrl.patch_fx(original)
        self.assertEqual(ctrl.sha(lean),ctrl.TARGET_FX_SHA)
        self.assertEqual(ctrl.shadow_fx_with_original(lean,original),original)
        self.assertIn('bb54_slot_for_index(sy[',lean)
        self.assertNotIn('selected<128u',lean)

    def test_no_slot_definition_precedes_encoder(self):
        src=ctrl.patch_main(baseline('bboy_beta43.c',ctrl.BASE_MAIN_SHA))
        self.assertEqual(src.count('#define BB54_NO_SLOT 255u'),1)
        self.assertLess(src.index('#define BB54_NO_SLOT 255u'),src.index('void bb_patch_select_steps('))
        self.assertLess(src.index('bb54_slot_for_index(uint32_t original_id);'),src.index('void bb_patch_select_steps('))

    def test_pitch_diagnostic_reachable_for_legacy_gate(self):
        original=baseline('bboy_beta43.c',ctrl.BASE_MAIN_SHA)
        lean=ctrl.patch_main(original)
        self.assertIn('return BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT];',lean)
        self.assertIn('return BB_DX7_VOICE_BANK[bb_patch_index];',lean)
        self.assertEqual(lean.count('return BB_DX7_VOICE_BANK[bb_patch_index];'),1)
        for symbol in ('BB_DX7_PITCH_TEST_VOICE','BB_DX7_FM_STACK_VOICE',
                       'BB_DX7_FEEDBACK_VOICE','BB_DX7_FIXED316_VOICE',
                       'BB_DX7_MULTI_ALG5_VOICE'):
            self.assertIn(symbol,lean)
        # Presence in linked ELF still has to pass the inherited Beta 3.5/3.6
        # marker assertions during the user's real Mac JieLi compiler build.
        self.assertEqual(lean.count('if(idx>=BB54_FACTORY_COUNT){'),1)
        self.assertIn('if(bb54_slot_for_index(idx)==BB54_NO_SLOT)idx=0u;',lean)

    def test_factory_subset_fingerprint_and_linked_bank(self):
        original=baseline('bboy_beta43.c',ctrl.BASE_MAIN_SHA)
        _,items,_,_,_=ctrl._bank_chunk(original)
        full=bytes(int(v) for item in items for v in item.split(','))
        self.assertEqual(hashlib.sha256(full).hexdigest(),ctrl.ORIGINAL_BANK_SHA)
        compact=ctrl.pinned_compact_bank(full)
        self.assertEqual(len(compact),6400)
        self.assertEqual(hashlib.sha256(compact).hexdigest(),ctrl.COMPACT_BANK_SHA)
        synthetic=b'PREFIX'+compact+b'SUFFIX'
        self.assertEqual(ctrl.verify_compact_link(synthetic,full),compact)
        for changed in (full[:-1]+bytes([full[-1]^1]), b'nope'):
            with self.assertRaises(ctrl.Stop):ctrl.pinned_compact_bank(changed)
        damaged=bytearray(synthetic);damaged[100]^=1
        with self.assertRaises(ctrl.Stop):ctrl.verify_compact_link(bytes(damaged),full)
        with self.assertRaises(ctrl.Stop):ctrl.verify_compact_link(synthetic+compact,full)

    def test_inherited_bank_gate_is_scoped_and_restored(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta897_lean50.py').read_text()
        self.assertIn('original_bank_module._verified54=compact',builder)
        self.assertIn('original_bank_module._verified54=old_original_bank',builder)
        self.assertIn("seed['build_app']=original_build_app",builder)
        self.assertIn("compact_seen==[1]",builder)
        self.assertIn('lean.verify_compact_link(app,original)',builder)
        self.assertIn('base.build()',builder)

    def test_modified_origins_rejected(self):
        with self.assertRaises(ctrl.Stop):ctrl.patch_main('different source')
        with self.assertRaises(ctrl.Stop):ctrl.patch_fx('different source')

    def test_source_file_preserves_device_update_guard(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta897_lean50.py').read_text()
        self.assertIn('base.build()',builder)
        self.assertIn('RESULT: OUTER/BOOT PREFLIGHT PASS',builder)
        self.assertIn('spare>=16384',builder)
        self.assertIn('Stage M diagnostic',builder)
        self.assertIn('RAM PROJECT SAVE ONLY',builder)

if __name__=='__main__':unittest.main()
