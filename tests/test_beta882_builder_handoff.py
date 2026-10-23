"""Beta882 regressions for checked nested builder SHA hand-off and Mac launcher."""
from __future__ import annotations
import importlib.util,sys,types,subprocess,shutil,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta882_tail_tune_controls as ctrl

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.parent=types.ModuleType('build_beta878_chop_only')
        self.parent.ctrl=types.SimpleNamespace(TARGET_SHA='sha778')
        self.previous=types.ModuleType('build_beta881_delay_declick')
        self.inspector=types.ModuleType('beta71_stage_d_finalize')
        self.inspector.inspect=lambda *args,**kwargs:None
        self.trace=[]
        def make_transformers(old_patch,old_shadow,sha778):
            self.assertEqual(sha778,'sha778')
            def forward(s):
                self.trace.append('778->780')
                return old_patch(s)
            def reverse(s):
                self.trace.append('780->778')
                return old_shadow(s)
            return forward,reverse
        self.previous.make_transformers=make_transformers
        spec=importlib.util.spec_from_file_location('builder882_under_test',TOOLS/'build_beta882_tail_tune.py')
        self.module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'build_beta878_chop_only':self.parent,
                                     'build_beta881_delay_declick':self.previous,
                                     'beta71_stage_d_finalize':self.inspector}):
            spec.loader.exec_module(self.module)

    def test_nested_transform_follows_780_without_wrong_hash(self):
        def prev_patch(s):
            self.assertEqual(self.parent.ctrl.TARGET_SHA,'sha778')
            self.trace.append('old patch')
            return s+'780'
        def prev_shadow(s):
            self.assertEqual(self.parent.ctrl.TARGET_SHA,'sha778')
            self.trace.append('old reverse')
            self.assertTrue(s.endswith('780'))
            return s[:-3]
        fwd,rev=self.module.make_transformers(prev_patch,prev_shadow,'sha778')
        with patch.object(ctrl,'patch',side_effect=lambda s:s+'781') as patch781,\
             patch.object(ctrl,'shadow',side_effect=lambda s:s[:-3]) as shadow781:
            self.assertEqual(fwd('ABC'),'ABC780781')
            self.assertEqual(rev('ABC780781'),'ABC')
        self.assertEqual(self.trace,['778->780','old patch','780->778','old reverse'])
        self.assertEqual(patch781.call_count,1)
        self.assertEqual(shadow781.call_count,1)
        self.assertEqual(self.parent.ctrl.TARGET_SHA,'sha778')

    def test_module_identity_and_paths(self):
        self.assertEqual(self.module.TARGET,'FM-1_781')
        self.assertEqual(self.module.BUNDLE.name,'Beta882_TailTune_Review_Bundle.zip')
        self.assertIn('FM-1_781_REVIEW_ONLY',self.module.CANDIDATE.name)
        self.assertNotEqual(self.module.BUNDLE.name,'Beta881_DelayDeclick_Review_Bundle.zip')

    def test_mac_launcher_has_required_reference_arguments(self):
        launcher=ROOT/'scripts/build-beta882-tail-tune-macos.sh'
        s=launcher.read_text()
        for token in ('--stock "$STOCK"','--reference998 "$REF998"',
                      '--reference999 "$REF999"','set -euo pipefail',
                      'FM1_STOCK_V15','FM1_BBOY_998','FM1_BBOY_999'):
            self.assertIn(token,s)
        bash=shutil.which('bash')
        if bash:
            p=subprocess.run([bash,'-n',str(launcher)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)

    def test_failed_child_does_not_change_parent_sha(self):
        def broken(_):raise RuntimeError('deliberate abort')
        fwd,_=self.module.make_transformers(broken,lambda x:x,'sha778')
        with self.assertRaisesRegex(RuntimeError,'deliberate abort'):
            fwd('SRC')
        self.assertEqual(self.parent.ctrl.TARGET_SHA,'sha778')

if __name__=='__main__':unittest.main()
