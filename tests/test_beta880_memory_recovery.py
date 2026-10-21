"""Lightweight tests, plus real full-source pinned 773->775->778->779 check."""
import sys,unittest,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta880_memory_recovery_controls as changes

class TestMemoryRecovery(unittest.TestCase):
    def test_ring_budget(self):
        self.assertEqual(changes.OLD_RING-changes.NEW_RING,512)
        self.assertEqual(changes.NEW_RING*8/44100,0.46439909297052157)
    def test_unique_delta_contract(self):
        self.ensure_fake_beta78()
        keys=[tag for _,_,tag in changes.edits()]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(len(keys),9)
    @staticmethod
    def ensure_fake_beta78():
        if 'beta78_beat_repeat_controls' not in sys.modules:
            try:__import__('beta78_beat_repeat_controls')
            except ModuleNotFoundError:
                mod=types.ModuleType('beta78_beat_repeat_controls')
                mod.REPEAT_DSP='A synthetic unit fixture; real Mac tests load existing beta78 source.'
                sys.modules['beta78_beat_repeat_controls']=mod
    def test_reverse_anchors_with_existing_ui_duplicates(self):
        # Regression: the first release's reverse-check matched a generic
        # silence-input call that occurs on several UI navigation paths.
        # Build an artificial parent with deliberately duplicated short
        # statements, then require every *scoped* post-edit anchor to occur
        # exactly once and restore the original bytes.
        self.ensure_fake_beta78()
        changeset=changes.edits()
        unrelated=('\nstatic void unrelated(void) {\n'
                   'bb74_fx_active=0u;bb74_repeat_div=0u;\n'
                   'bb53_mixer_prev=notes;\n'
                   '    bb430_silence_input_edges(notes);\n}\n')
        baseline='\n\n'.join(old for old,_,_ in changeset)+unrelated
        edited=baseline
        for old,new,label in changeset:
            self.assertEqual(edited.count(old),1,'forward '+label)
            edited=edited.replace(old,new,1)
        for old,new,label in reversed(changeset):
            self.assertEqual(edited.count(new),1,'reverse '+label)
            edited=edited.replace(new,old,1)
        self.assertEqual(edited,baseline)

    def test_sound_safe_mixer(self):
        self.ensure_fake_beta78()
        self.assertIn('bb53_mute[c]^=1u',changes.MIXER_AFTER)
        self.assertIn('bb65_muted^=1u',changes.MIXER_AFTER)
        self.assertNotIn('bb78_repeat_latched',changes.MIXER_AFTER)
        self.assertIn('bb77_delay_mix',str(changes.edits()))
    @unittest.skipUnless((ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c').is_file(),
                         'Requires pinned hardware source on the user Mac')
    def test_full_real_source_reversibility(self):
        sha=changes.initialise_target_from_pinned_sources(ROOT)
        self.assertEqual(len(sha),64)
        self.assertNotEqual(sha,changes.PARENT_SHA)
    def test_reject_wrong_parent(self):
        with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):
            changes.patch('not FM-1_778 source')

if __name__=='__main__':unittest.main()
