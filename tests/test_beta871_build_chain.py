"""Regression for the FM-1_775 inherited builder's actual SHA stage ordering.

The previous tests checked 773->775 audio, but not the fact that the
773 parent builder reads its mutable TARGET_SHA for its own internal guard.
These tests exercise the real 772->773->775 and reverse transformation.
"""
import unittest
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta87_dual_comp_controls as parent
import beta871_comp_punch_controls as child
import beta871_stage_order as stage
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'
BUILDER=ROOT/'hardware/ac791n/tools/build_beta871_comp_punch.py'


class TestInheritedBuildStage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source773=PIN.read_text()
        if child.sha(cls.source773)!=child.PARENT_SHA:
            raise AssertionError('wrong pinned FM-1_773 source')
        if parent.sha(cls.source773)!=parent.TARGET_SHA:
            raise AssertionError('parent FM-1_773 target hash differs')
        cls.source772=parent.shadow(cls.source773)

    def test_773_pinned_parent_matches_compressor_baseline(self):
        self.assertEqual(parent.sha(self.source772),parent.PARENT_SHA)
        self.assertEqual(parent.patch(self.source772),self.source773)

    def test_real_previous_failure_reproduced(self):
        original=parent.TARGET_SHA
        try:
            parent.TARGET_SHA=child.TARGET_SHA
            with self.assertRaisesRegex(ValueError,'773 generated source fingerprint mismatch'):
                parent.patch(self.source772)
        finally:
            parent.TARGET_SHA=original

    def test_fixed_real_transform_chain_and_reverse(self):
        original=parent.TARGET_SHA
        try:
            # Simulate the precise parent globals set by the Beta 8.7.1 build.
            parent.TARGET_SHA=child.TARGET_SHA
            intermediate=stage.run_parent_transform(parent,original,parent.patch,self.source772)
            self.assertEqual(intermediate,self.source773)
            self.assertEqual(parent.TARGET_SHA,child.TARGET_SHA)
            output775=child.patch(intermediate)
            self.assertEqual(child.sha(output775),child.TARGET_SHA)
            unpatched773=child.shadow(output775)
            restored772=stage.run_parent_transform(parent,original,parent.shadow,unpatched773)
            self.assertEqual(restored772,self.source772)
            self.assertEqual(parent.TARGET_SHA,child.TARGET_SHA)
        finally:
            parent.TARGET_SHA=original

    def test_restores_hash_on_failure(self):
        original=parent.TARGET_SHA
        try:
            parent.TARGET_SHA=child.TARGET_SHA
            with self.assertRaises(ValueError):
                stage.run_parent_transform(parent,original,parent.patch,'broken parent')
            self.assertEqual(parent.TARGET_SHA,child.TARGET_SHA)
            with self.assertRaises(ValueError):
                stage.run_parent_transform(parent,original,parent.shadow,'broken child')
            self.assertEqual(parent.TARGET_SHA,child.TARGET_SHA)
        finally:
            parent.TARGET_SHA=original

    def test_builder_uses_helper_for_both_directions(self):
        b=BUILDER.read_text()
        self.assertIn('import beta871_stage_order as stage',b)
        self.assertIn('stage.run_parent_transform(b87.ctrl,old_target_hash,old_patch,s)',b)
        self.assertIn('stage.run_parent_transform(b87.ctrl,old_target_hash,old_shadow,source773)',b)
        self.assertIn('b87.ctrl.TARGET_SHA=ctrl.TARGET_SHA',b)
        self.assertIn('b87.ctrl.TARGET_SHA=old_target_hash',b)

if __name__=='__main__': unittest.main()
