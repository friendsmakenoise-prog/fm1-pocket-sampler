"""Host simulation of the read-only pre-FM812 NOR backup utility."""
from __future__ import annotations
from contextlib import nullcontext
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
SCRIPT=ROOT/'scripts/beta123_backup_active_nor.py'
spec=importlib.util.spec_from_file_location('fm811_nor_backup', SCRIPT)
backup=importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class BackupTests(unittest.TestCase):
    def _simulated(self,identity='FM-1_811'):
        calls=[]
        ports=types.SimpleNamespace(inputs=['Felucca'],outputs=['Felucca'])
        midi=types.SimpleNamespace(open_input=lambda p:nullcontext('RX'),
                                   open_output=lambda p:nullcontext('TX'))
        usb=types.SimpleNamespace(
            list_ports=lambda:ports,
            probe_identity=lambda *args,**kwargs:identity,
            _mido=lambda:midi)
        def read_abc(rx,tx,mido,wire,slot):
            calls.append(slot)
            return bytes([ord(slot)])*76800
        def read_dx7(rx,tx,mido,wire):
            calls.append('DX7')
            return b'D'*8192
        sample=types.ModuleType('beta100_sample_swap')
        sample.modules=lambda:(object(),usb)
        sample._read=read_abc
        dx7=types.ModuleType('beta122_dx7_swap')
        dx7._read_bank=read_dx7
        wire=types.ModuleType('bboy_dx7_wire')
        wire.inspect_bank=lambda raw: None
        return calls,{'beta100_sample_swap':sample,
                       'beta122_dx7_swap':dx7,'bboy_dx7_wire':wire}

    def test_reads_every_nor_asset_twice_without_writes(self):
        calls,modules=self._simulated()
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,modules):
            folder,manifest=backup.snapshot('Felucca',Path(d))
            self.assertEqual(calls,['A','A','B','B','C','C','DX7','DX7'])
            self.assertTrue(manifest['read_only'])
            self.assertFalse(manifest['device_modified'])
            self.assertEqual(set(manifest['content']),{'A.ulaw','B.ulaw','C.ulaw','dx7_bank.bin'})
            for s in 'ABC':
                self.assertEqual((folder/(s+'.ulaw')).read_bytes(),
                                 bytes([ord(s)])*76800)
            self.assertEqual((folder/'dx7_bank.bin').read_bytes(),b'D'*8192)
            disk=json.loads((folder/'manifest.json').read_text())
            self.assertEqual(disk['firmware'],'FM-1_811')

    def test_non_fm811_device_is_refused_before_reading(self):
        calls,modules=self._simulated('FM-1_812')
        with tempfile.TemporaryDirectory() as d,patch.dict(sys.modules,modules):
            with self.assertRaisesRegex(RuntimeError,'working FM-1_811'):
                backup.snapshot('Felucca',Path(d))
            self.assertEqual(calls,[])

    def test_source_uses_only_read_protocol(self):
        text=SCRIPT.read_text()
        self.assertEqual(text.count('sample._read('),2)
        self.assertEqual(text.count('dx7._read_bank('),2)
        for unwanted in ('_exchange(', 'wire.BEGIN','wire.DATA','wire.COMMIT',
                         'subprocess', 'sample.send(', 'dx7.send('):
            self.assertNotIn(unwanted,text)


if __name__=='__main__':unittest.main()
