"""Regression for FM-1_778 -> 779 inherited target-SHA builder collision.

No firmware build, USB I/O or flash access. Exercises the ACTUAL nested
make_transformers() code from the installer, with a strict hash-reading
stand-in for the inherited parent patch and its original stage helper API.
"""
from __future__ import annotations
import ast
from pathlib import Path
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta880_memory_recovery.py'


def load_transform_factory(parent, outer_ctrl):
    """Extract real function body without importing the heavy Mac SDK chain."""
    source=BUILDER.read_text(encoding='utf-8')
    tree=ast.parse(source, filename=str(BUILDER))
    nodes=[node for node in tree.body if isinstance(node,ast.FunctionDef)
           and node.name=='make_transformers']
    if len(nodes)!=1:
        raise AssertionError('Missing unique production transformer factory')
    m=ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(m)
    context={'parent':parent,'ctrl':outer_ctrl}
    exec(compile(m,str(BUILDER),'exec'),context)
    return context['make_transformers']


class TestPinnedSourceHashBoundary(unittest.TestCase):
    def make_fixture(self):
        pinned_778='pinned-FM-1_778-sha'
        outer_779='derived-FM-1_779-sha'
        ctrl778=types.SimpleNamespace(TARGET_SHA=outer_779)
        record=[]
        def original_patch(s):
            self.assertEqual(ctrl778.TARGET_SHA,pinned_778)
            self.assertEqual(s,'775-source')
            record.append('patch-778')
            return '778-source'
        def original_shadow(s):
            self.assertEqual(ctrl778.TARGET_SHA,pinned_778)
            self.assertEqual(s,'778-source')
            record.append('shadow-778')
            return '775-source'
        def run_parent_transform(module,pin,fn,source):
            self.assertIs(module,ctrl778)
            record.append('enter-pinned')
            previous=module.TARGET_SHA
            try:
                module.TARGET_SHA=pin
                return fn(source)
            finally:
                module.TARGET_SHA=previous
                record.append('restore-outer')
        stage=types.SimpleNamespace(run_parent_transform=run_parent_transform)
        parent=types.SimpleNamespace(ctrl=ctrl778,stage=stage)
        def patch779(s):
            self.assertEqual(ctrl778.TARGET_SHA,outer_779)
            self.assertEqual(s,'778-source')
            record.append('patch-779')
            return '779-source'
        def shadow779(s):
            self.assertEqual(ctrl778.TARGET_SHA,outer_779)
            self.assertEqual(s,'779-source')
            record.append('shadow-779')
            return '778-source'
        outer=types.SimpleNamespace(patch=patch779,shadow=shadow779)
        maker=load_transform_factory(parent,outer)
        patch,shadow=maker(original_patch,original_shadow,pinned_778)
        return patch,shadow,ctrl778,record,outer_779

    def test_forward_hash_is_778_then_779(self):
        patch,_,source_module,record,outer_sha=self.make_fixture()
        self.assertEqual(patch('775-source'),'779-source')
        self.assertEqual(source_module.TARGET_SHA,outer_sha)
        self.assertEqual(record,['enter-pinned','patch-778','restore-outer','patch-779'])

    def test_reverse_hash_is_779_then_778(self):
        patch,shadow,source_module,record,outer_sha=self.make_fixture()
        self.assertEqual(shadow(patch('775-source')),'775-source')
        self.assertEqual(source_module.TARGET_SHA,outer_sha)
        self.assertEqual(record, ['enter-pinned','patch-778','restore-outer','patch-779',
                                  'shadow-779','enter-pinned','shadow-778','restore-outer'])

    def test_original_patch_failure_restores_outer_sha(self):
        patch,_,source_module,record,outer_sha=self.make_fixture()
        with self.assertRaises(AssertionError):
            patch('deliberately wrong parent')
        self.assertEqual(source_module.TARGET_SHA,outer_sha)
        self.assertEqual(record,['enter-pinned','restore-outer'])

    @unittest.skipUnless((ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c').is_file(),
                         'Real pinned FM-1_773 source is only in complete Mac checkout')
    def test_real_773_to_779_roundtrip_under_nested_parent_hash(self):
        """Do not fake the source hashes if the original Mac baseline is available."""
        import sys
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        import beta871_comp_punch_controls as c775
        import beta878_chop_only_controls as c778
        import beta880_memory_recovery_controls as c779
        import build_beta880_memory_recovery as build
        s773=(ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c').read_text()
        s775=c775.patch(s773)
        s778=c778.patch(s775)
        expected=c779.initialise_target_from_pinned_sources(ROOT)
        self.assertEqual(c779.sha(s778),c779.PARENT_SHA)
        previous=c778.TARGET_SHA
        self.assertNotEqual(previous,expected)
        try:
            c778.TARGET_SHA=expected  # Inherited builder's *outer* 779 gate.
            forward,reverse=build.make_transformers(c778.patch,c778.shadow,previous)
            s779=forward(s775)
            self.assertEqual(c779.sha(s779),expected)
            self.assertEqual(reverse(s779),s775)
            self.assertEqual(c778.TARGET_SHA,expected)
        finally:
            c778.TARGET_SHA=previous

    def test_prior_bug_is_rejected_by_parent_guard(self):
        patch,_,module,_,outer_sha=self.make_fixture()
        # The old builder called original_patch without restoring 778's hash.
        # The factory itself must now successfully chain these two callbacks.
        self.assertEqual(module.TARGET_SHA,outer_sha)
        self.assertEqual(patch('775-source'),'779-source')
        self.assertEqual(module.TARGET_SHA,outer_sha)

if __name__=='__main__':unittest.main()
