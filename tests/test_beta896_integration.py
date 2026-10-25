"""One compact Stage N -> FM-1_785 source integration regression (offline)."""
from __future__ import annotations
import hashlib,importlib.util,unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTRL=ROOT/'hardware/ac791n/tools/beta896_persistence_controls.py'
spec=importlib.util.spec_from_file_location('fm785_ctrl',CTRL)
ctrl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctrl)

class Integration(unittest.TestCase):
    def test_source_patch_reverses_and_has_unique_identifier(self):
        # Synthetic fixture; actual Mac builder independently hashes full
        # pinned FM-1_781 -> 783 source and reverses 785 -> 783 -> 781.
        s=('static void bb783_home_save_controls(uint32_t pressed,uint32_t released,'
           '\nbb783_save_long=1u;bb71_restore_snapshot(notes);'
           '\nif(!bb783_save_long)bb71_take_snapshot(notes);'
           '\n"SAVE / HOLD LOAD"'
           '\nBB783 SAVE HOME RAM SNAPSHOT 783\n')
        old=ctrl.BASE_SHA
        try:
            ctrl.BASE_SHA=hashlib.sha256(s.encode()).hexdigest()
            changed=ctrl.patch(s)
            self.assertEqual(ctrl.shadow(changed),s)
            self.assertEqual(changed.count(ctrl.JOURNAL_INCLUDE),1)
        finally:ctrl.BASE_SHA=old
        self.assertEqual(ctrl.TARGET,'FM-1_785')
        self.assertNotEqual(ctrl.TARGET,'FM-1_784')
    def test_refuse_changed_source_and_ambiguous_anchors(self):
        with self.assertRaisesRegex(ValueError,'not audited'):
            ctrl.patch('an unaudited firmware')
    def test_no_real_flash_io_adapter_or_authorisation(self):
        src=(ROOT/'hardware/ac791n/project/bbn_persistence_bridge.c').read_text()
        self.assertIn('#error "FM-1_785 does not authorise embedded flash writes:',src)
        self.assertIn('bb71_restore_snapshot(notes)',src)
        self.assertNotIn('bbn_save(',src)
        self.assertNotIn('bbn_load(',src)
        self.assertIn('bb785_load_or_restore',src)
        self.assertIn('bb785_save_after_snapshot',src)
        for forbidden in ('fl_erase4k_ram','fl_prog_ram','ota_erase(', 'ota_prog(',
                          'flash_erase(', 'flash_program('):
            self.assertNotIn(forbidden,src)
    def test_journal_runtime_refuses_zero_base_and_out_of_flash(self):
        source=(ROOT/'hardware/ac791n/project/bbn_journal.c').read_text()
        self.assertIn('io->base!=0u',source)
        self.assertIn('io->base<=0x00100000u-BBN_REGION',source)
    def test_builder_targets_pinned_783_performance_chain(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta896_project_bridge.py').read_text()
        self.assertIn('build_beta891_home_save as parent',builder)
        self.assertIn('beta896_persistence_controls as ctl',builder)
        self.assertNotIn('build_beta895_readonly_diagnostic',builder)
        self.assertIn('save.shadow=shadow_source',builder)
        self.assertIn('musical.regen=materialise',builder)
        self.assertIn('RESULT: OUTER/BOOT PREFLIGHT PASS',builder)
        self.assertIn('free_tail>=16384',builder)
        self.assertIn('JieLi app free tail before bank repackage',builder)
        self.assertNotIn("seed['build_app']=lambda",builder)
        self.assertEqual(ctrl.JOURNAL_INCLUDE,'#include "bbn_persistence_bridge.c"\n')

if __name__=='__main__':unittest.main()
