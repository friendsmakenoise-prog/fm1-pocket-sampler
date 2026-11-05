"""Offline checks for failed FM812 first-boot read-only NOR diagnostic."""
from __future__ import annotations
from contextlib import nullcontext
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'scripts/beta123_fm812_readonly_triage.py'
spec=importlib.util.spec_from_file_location('fm812_readonly_triage',SCRIPT)
triage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(triage)


class ReadonlyFieldTriageTests(unittest.TestCase):
    def test_never_contains_destructive_midi_operations(self):
        src=SCRIPT.read_text()
        self.assertIn("sample._read(rx,tx,mido,swire,slot)",src)
        self.assertIn("dx7._read_bank(rx,tx,mido,dx7wire)",src)
        for forbidden in ("._exchange(",".send(","wire.BEGIN","wire.COMMIT",
                          "wire.DATA","--send","fl_erase","subprocess.run"):
            self.assertNotIn(forbidden,src)

    def test_refuses_damaged_backups_before_device_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'A.ulaw'
            path.write_bytes(b'A'*76800)
            with self.assertRaisesRegex(ValueError,'backup SHA mismatch'):
                triage.validate_backup(Path(folder),['A'])

    def fake_modules(self,data):
        history=[]
        ports=types.SimpleNamespace(inputs=['Felucca'],outputs=['Felucca'])
        device=types.SimpleNamespace(list_ports=lambda:ports,
            probe_identity=lambda *args,**kwargs:'FM-1_812',
            _mido=lambda:types.SimpleNamespace(
                open_input=lambda _:nullcontext('RX'),
                open_output=lambda _:nullcontext('TX')))
        samples=types.ModuleType('beta100_sample_swap')
        samples.modules=lambda:(object(),device)
        samples._read=lambda *args:(history.append('sample'),data)[1]
        dx7=types.ModuleType('beta122_dx7_swap')
        dx7._read_bank=lambda *args:(history.append('dx7'),data)[1]
        wire=types.ModuleType('bboy_dx7_wire')
        return history, {'beta100_sample_swap':samples,
                         'beta122_dx7_swap':dx7,
                         'bboy_dx7_wire':wire}

    def test_unchanged_bank_is_diagnosed_not_rewritten(self):
        raw=b'X'*76800
        history,modules=self.fake_modules(raw)
        with patch.dict(sys.modules,modules),patch.object(triage,'validate_backup',
                                                          return_value={'A':raw}):
            self.assertEqual(triage.diagnose('Felucca',['A']),0)
        self.assertEqual(history,['sample'])

    def test_missing_bank_not_reported_as_erased(self):
        history,modules=self.fake_modules(None)
        with patch.dict(sys.modules,modules),patch.object(triage,'validate_backup',
                                                          return_value={'DX7':b'B'*8192}):
            self.assertEqual(triage.diagnose('Felucca',['DX7']),3)
        self.assertEqual(history,['dx7'])


if __name__=='__main__':unittest.main()
