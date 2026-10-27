"""Stage P: pinned FM785 source, complete journal engine and no flash claim."""
import importlib.util, unittest,hashlib,zipfile,zlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
FILE=TOOLS/'beta898_stagep_controls.py'
spec=importlib.util.spec_from_file_location('stagep_ctrl',FILE)
ctrl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctrl)

class StagePTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture=ROOT/'tests/fixtures/beta898_installed_fm785_main.c.zlib'
        if not fixture.is_file():raise AssertionError('STOP: pinned FM785 source fixture missing')
        cls.baseline=zlib.decompress(fixture.read_bytes()).decode()
        if ctrl.sha(cls.baseline)!=ctrl.OLD_MAIN_SHA:
            raise AssertionError('STOP: FM785 baseline fixture changed')
    def test_new_source_reverses_to_installed(self):
        newer=ctrl.patch_main(self.baseline)
        self.assertEqual(ctrl.shadow_main(newer),self.baseline)
        self.assertEqual(newer.count('#include "bbn_journal.c"'),1)
        self.assertEqual(newer.count('#include "bbn_persistence_bridge.c"'),1)
    def test_unchanged_musical_dsp_audio_and_samples(self):
        changed=ctrl.patch_main(self.baseline)
        self.assertEqual(len(changed.splitlines())-len(self.baseline.splitlines()),1)
        self.assertEqual(changed.replace(ctrl.NEW_ANCHOR,ctrl.OLD_ANCHOR),self.baseline)
    def test_50_presets_still_pinned(self):
        self.assertIn('BB54_COMPACT_COUNT 50u',self.baseline)
        self.assertIn('bb54_slot_for_index',self.baseline)
    def test_fails_on_unverified_source(self):
        with self.assertRaisesRegex(ValueError,'unrecognised'):
            ctrl.patch_main(self.baseline+' ')
    def test_compiled_backend_is_unassigned(self):
        c=(ROOT/'hardware/ac791n/project/bbn_persistence_bridge.c').read_text()
        self.assertIn('static const bbn_io bb786_io = { 0, BBN_BASE_UNASSIGNED, 0, 0, 0 };',c)
        self.assertIn('BBN_FM786_AUTHORISE_NOR 0',c)
        self.assertIn('#error',c)
        for token in ('bbn_save(&bb786_io','bbn_load(&bb786_io','bb71_restore_snapshot(notes)','bb54_slot_for_index'):
            self.assertIn(token,c)
        for token in ('ota_erase(', 'ota_prog(', 'flash_erase(', 'flash_program(', 'fl_prog_ram', 'fl_erase4k_ram'):
            self.assertNotIn(token,c)
    def test_journal_engine_not_a_stub(self):
        c=(ROOT/'hardware/ac791n/project/bbn_journal.c').read_text()
        for item in ('bbn_probe_slot', 'bbn_load_slot','bbn_save', 'bbn_load', 'io->erase4k', 'io->program', 'bbn_done', 'bbn_crc'):
            self.assertIn(item,c)
        self.assertIn('io->base!=BBN_BASE_UNASSIGNED',c)
        self.assertIn('io->base!=0u',c)
        self.assertNotIn('#include <string.h>',c)
    def test_memory_guards_kept(self):
        build=(TOOLS/'build_beta898_stagep_core.py').read_text()
        for token in ('free_tail>=16384','RESULT: OUTER/BOOT PREFLIGHT PASS',
                      'PARENT_SHA','original_regen','PARENT_FW','BBN_BASE_UNASSIGNED',
                      'app.count(ctl.TARGET.encode())==2'):
            self.assertIn(token,build)
    def test_firmware_version_incremented(self):
        self.assertEqual(ctrl.PRODUCT,'FM-1_786')
        self.assertNotEqual(ctrl.PRODUCT,'FM-1_785')

if __name__=='__main__':unittest.main()
