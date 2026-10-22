"""Regression for nested 778/779/780 SHA hand-off and exact Mac CLI args."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
try:
    import beta880_memory_recovery_controls as ctrl779
except ModuleNotFoundError:
    # ZIP-only/offline smoke tests: supply a stand-in for the older builder
    # module. On the real Mac repo the original beta880 module is used.
    ctrl779=types.ModuleType('beta880_memory_recovery_controls')
    ctrl779.TARGET_SHA=None
    ctrl779.patch=lambda source:source  # replaced by mock in isolated test
    ctrl779.shadow=lambda source:source
import beta881_delay_declick_controls as ctrl780


def run_transform_under_target(module,target,callback,source):
    current=module.TARGET_SHA
    try:
        module.TARGET_SHA=target
        return callback(source)
    finally:
        module.TARGET_SHA=current


class BuilderHandoffTests(unittest.TestCase):
    def setUp(self):
        self.stub=types.ModuleType('build_beta878_chop_only')
        self.stub.ctrl=types.SimpleNamespace(TARGET_SHA='outer-sha780')
        self.stub.stage=types.SimpleNamespace(run_parent_transform=run_transform_under_target)
        path=TOOLS/'build_beta881_delay_declick.py'
        spec=importlib.util.spec_from_file_location('bb881_builder_under_test',path)
        self.module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'build_beta878_chop_only':self.stub,
                                     'beta880_memory_recovery_controls':ctrl779}):
            spec.loader.exec_module(self.module)

    def test_nested_parent_uses_each_original_sha(self):
        prior=ctrl779.TARGET_SHA
        trace=[]
        def old_patch(text):
            self.assertEqual(self.stub.ctrl.TARGET_SHA,'sha778')
            trace.append('778');return text+'778'
        def old_shadow(text):
            self.assertEqual(self.stub.ctrl.TARGET_SHA,'sha778')
            trace.append('undo778');return text[:-3]
        def patch779(text):
            self.assertEqual(ctrl779.TARGET_SHA,ctrl780.PARENT_SHA)
            self.assertTrue(text.endswith('778'))
            trace.append('779');return text+'779'
        def shadow779(text):
            self.assertEqual(ctrl779.TARGET_SHA,ctrl780.PARENT_SHA)
            self.assertTrue(text.endswith('779'))
            trace.append('undo779');return text[:-3]
        def patch780(text):
            self.assertTrue(text.endswith('779'))
            trace.append('780');return text+'780'
        def shadow780(text):
            self.assertTrue(text.endswith('780'))
            trace.append('undo780');return text[:-3]
        x,y=self.module.make_transformers(old_patch,old_shadow,'sha778')
        with patch.object(ctrl779,'patch',patch779),patch.object(ctrl779,'shadow',shadow779),\
             patch.object(ctrl780,'patch',patch780),patch.object(ctrl780,'shadow',shadow780):
            self.assertEqual(x('src'),'src778779780')
            self.assertEqual(y('src778779780'),'src')
        self.assertEqual(ctrl779.TARGET_SHA,prior)
        self.assertEqual(self.stub.ctrl.TARGET_SHA,'outer-sha780')
        self.assertEqual(trace,['778','779','780','undo780','undo779','undo778'])

    def test_SHA_scope_restored_after_inner_failure(self):
        before=ctrl779.TARGET_SHA
        def crash(_):raise ValueError('deliberate failure')
        with self.assertRaisesRegex(ValueError,'deliberate failure'):
            self.module.with_779_sha(crash,'source')
        self.assertEqual(ctrl779.TARGET_SHA,before)

    def test_exact_product_and_non_overwriting_output(self):
        self.assertEqual(self.module.TARGET,'FM-1_780')
        self.assertNotEqual(self.module.BUNDLE.name,'Beta880_MemoryRecovery_Review_Bundle.zip')
        self.assertTrue(self.module.BUNDLE.name.endswith('_Review_Bundle.zip'))

    def test_launcher_forwards_all_three_pinned_files(self):
        f=ROOT/'scripts/build-beta881-delay-declick-macos.sh'
        s=f.read_text()
        for x in ('--stock "$STOCK"','--reference998 "$REF998"',
                  '--reference999 "$REF999"','set -euo pipefail','FM1_STOCK_V15'):
            self.assertIn(x,s)
        import shutil,subprocess
        bash=shutil.which('bash')
        if bash:
            out=subprocess.run([bash,'-n',str(f)],capture_output=True,text=True)
            self.assertEqual(out.returncode,0,out.stderr)

if __name__=='__main__':unittest.main()
