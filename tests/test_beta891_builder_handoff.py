"""Offline builder compatibility tests; no JieLi compilation or hardware I/O."""
from __future__ import annotations
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta891_home_save_controls as save

class TestBuilderHandoff(unittest.TestCase):
    def test_builder_does_not_flash(self):
        script=(ROOT/'hardware/ac791n/tools/build_beta891_home_save.py').read_text()
        self.assertIn('fx.parent.ctrl=make_source_proxy(legacy)',script)
        self.assertIn('fx.validate_linked=validate_linked',script)
        self.assertIn('fx.parent.ctrl=old_ctrl',script)
        self.assertIn('fx.validate_linked=old_validate',script)
        for bad in ('serial.Serial(', 'mido.open_output(', 'flash_write(', 'flash_erase(', 'ota_prog('):
            self.assertNotIn(bad,script)

    def test_parent_builder_sha_pinned(self):
        script=(ROOT/'hardware/ac791n/tools/build_beta891_home_save.py').read_text()
        import re
        self.assertRegex(script,r"PARENT_BUILDER_SHA='[a-f0-9]{64}'")
        self.assertRegex(script,r"PARENT_FX_SHA='[a-f0-9]{64}'")

    def test_source_proxy_reverses(self):
        # Load ONLY the orchestrator with inert substitutes for Mac-only
        # inherited builders. No firmware build, stock reads or device I/O.
        import importlib.util,sys,types,zlib
        fixture=ROOT/'tests/fixtures/beta891_fm781_main.c.zlib'
        main781=zlib.decompress(fixture.read_bytes()).decode()
        stub=types.ModuleType('build_beta89_fx_recall')
        stub.parent=types.SimpleNamespace(ctrl=types.SimpleNamespace())
        stub.ctrl=types.SimpleNamespace()
        stub.GEN=ROOT/'unused'
        fw=types.ModuleType('beta71_stage_d_finalize')
        fw.inspect=lambda *_:None
        src=ROOT/'hardware/ac791n/tools/build_beta891_home_save.py'
        spec=importlib.util.spec_from_file_location('bb891_offline_builder',src)
        builder=importlib.util.module_from_spec(spec)
        old_fx=sys.modules.get('build_beta89_fx_recall')
        old_fw=sys.modules.get('beta71_stage_d_finalize')
        try:
            sys.modules['build_beta89_fx_recall']=stub
            sys.modules['beta71_stage_d_finalize']=fw
            spec.loader.exec_module(builder)
        finally:
            if old_fx is None:sys.modules.pop('build_beta89_fx_recall',None)
            else:sys.modules['build_beta89_fx_recall']=old_fx
            if old_fw is None:sys.modules.pop('beta71_stage_d_finalize',None)
            else:sys.modules['beta71_stage_d_finalize']=old_fw
        class Legacy:
            PARENT_SHA='baseline780';TARGET_SHA=save.PARENT_SHA;MARKER='old';TARGET='FM-1_781'
            sha=staticmethod(save.sha)
            @staticmethod
            def validate_lineage(root):return 'source780',main781
            @staticmethod
            def patch(s):
                if s!='source780':raise RuntimeError('Wrong parent source')
                return main781
            @staticmethod
            def shadow(s):
                if s!=main781:raise RuntimeError('Wrong reverse source')
                return 'source780'
        proxy=builder.make_source_proxy(Legacy)
        self.assertEqual(proxy.TARGET,save.TARGET)
        # Regression for the real Mac failure in build_beta882_tail_tune.py:
        # the inherited builder calls Path(ctrl.__file__) when repacking.
        self.assertEqual(Path(proxy.__file__).resolve(),Path(save.__file__).resolve())
        self.assertTrue(Path(proxy.__file__).is_file())
        self.assertEqual(Path(proxy.__file__).read_bytes(),Path(save.__file__).read_bytes())
        # Exercise the failing packaging expression, not just field presence.
        import io,zipfile
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,'w') as bundle:
            for control_path in (Path(src), Path(proxy.__file__)):
                bundle.write(control_path,control_path.name)
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(bundle.read(Path(save.__file__).name),Path(save.__file__).read_bytes())
        self.assertEqual(proxy.TARGET_SHA,save.TARGET_SHA)
        self.assertEqual(proxy.patch('source780'),save.patch(main781))
        self.assertEqual(proxy.shadow(save.patch(main781)),'source780')
        self.assertEqual(proxy.validate_lineage(ROOT)[1],save.patch(main781))

if __name__=='__main__':unittest.main()
