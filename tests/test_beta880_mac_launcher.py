"""Regression: hand required authenticated references through to inherited builder."""
from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO=Path(__file__).resolve().parents[1]
LAUNCHER=REPO/'scripts/build-beta880-memory-recovery-macos.sh'

class TestBeta880MacLauncher(unittest.TestCase):
    def _fixture(self, absent=False):
        td=tempfile.TemporaryDirectory()
        root=Path(td.name)/'checkout with spaces'
        (root/'scripts').mkdir(parents=True)
        (root/'hardware/ac791n/tools').mkdir(parents=True)
        shutil.copyfile(LAUNCHER,root/'scripts'/LAUNCHER.name)
        (root/'hardware/ac791n/tools/build_beta880_memory_recovery.py').write_text(
            'import sys,json; print(json.dumps(sys.argv[1:]))\n')
        ref=[root/'stock V15.fwsc',root/'FM-1 998.fwsc',root/'FM-1 999.fwsc']
        for p in (ref[:2] if absent else ref):p.write_bytes(b'test')
        env=os.environ.copy()
        env.update(FM1_STOCK_V15=str(ref[0]),FM1_BBOY_998=str(ref[1]),FM1_BBOY_999=str(ref[2]))
        return td,root,env,ref

    def test_arguments_reach_inherited_builder_quoted(self):
        td,root,env,ref=self._fixture()
        try:
            p=subprocess.run(['bash',str(root/'scripts'/LAUNCHER.name)],
                             capture_output=True,text=True,env=env)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual(json.loads(p.stdout.strip()),
                ['--stock',str(ref[0]),'--reference998',str(ref[1]),'--reference999',str(ref[2])])
        finally:td.cleanup()

    def test_missing_reference_stops_before_builder(self):
        td,root,env,ref=self._fixture(absent=True)
        try:
            p=subprocess.run(['bash',str(root/'scripts'/LAUNCHER.name)],
                             capture_output=True,text=True,env=env)
            self.assertEqual(p.returncode,2)
            self.assertIn('required pinned firmware reference missing',p.stderr)
            self.assertIn(str(ref[2]),p.stderr)
            self.assertEqual(p.stdout,'')
        finally:td.cleanup()

if __name__=='__main__':unittest.main()
