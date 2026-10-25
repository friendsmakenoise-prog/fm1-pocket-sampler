"""Host-only regression for Stage M's inherited argparse reference handoff.

No firmware runs. Test harness stubs python3 before the backend can execute.
"""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'build-beta895-fullflash-macos.sh'

class TestLauncher(unittest.TestCase):
    def test_bash_syntax(self):
        subprocess.run(['bash', '-n', str(SCRIPT)], check=True, capture_output=True)

    def test_required_three_refs_passthrough(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/'scripts').mkdir()
            (root/'bin').mkdir()
            dest=root/'scripts'/SCRIPT.name
            dest.write_bytes(SCRIPT.read_bytes())
            refs=[root/'V15 name.fwsc',root/'998 space.fwsc',root/'999 name.fwsc']
            for p in refs:p.write_bytes(b'placeholder test only')
            fake=root/'bin'/'python3'
            fake.write_text('#!/bin/sh\nprintf "@@%s\\n" "$@"\n')
            fake.chmod(0o755)
            env=dict(os.environ,PATH=str(root/'bin')+os.pathsep+os.environ.get('PATH',''),
                     FM1_STOCK_V15=str(refs[0]),FM1_BBOY_998=str(refs[1]),FM1_BBOY_999=str(refs[2]))
            proc=subprocess.run(['bash',str(dest)],env=env,capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            args=[line[2:] for line in proc.stdout.splitlines() if line.startswith('@@')]
            self.assertEqual(args,['hardware/ac791n/tools/build_beta895_readonly_diagnostic.py',
                                   '--stock',str(refs[0]),'--reference998',str(refs[1]),
                                   '--reference999',str(refs[2])])

    def test_missing_pinned_ref_stops_before_python(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/'scripts').mkdir()
            script=root/'scripts'/SCRIPT.name
            script.write_bytes(SCRIPT.read_bytes())
            root.joinpath('v15.fwsc').write_bytes(b'placeholder')
            root.joinpath('998.fwsc').write_bytes(b'placeholder')
            env=dict(os.environ,FM1_STOCK_V15=str(root/'v15.fwsc'),FM1_BBOY_998=str(root/'998.fwsc'),FM1_BBOY_999=str(root/'not-here.fwsc'))
            proc=subprocess.run(['bash',str(script)],env=env,capture_output=True,text=True)
            self.assertEqual(proc.returncode,2)
            self.assertIn('STOP: required pinned reference not found',proc.stderr)

if __name__=='__main__': unittest.main()
