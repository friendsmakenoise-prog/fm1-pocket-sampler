"""Stage E is deliberately OFFLINE. No project write APIs or firmware generated."""
from __future__ import annotations
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/project'
TOOLS=ROOT/'hardware/ac791n/tools'

class StageETests(unittest.TestCase):
    def test_host_compilation_and_fault_injection(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'bb71j_test'
            subprocess.run([os.environ.get('CC','cc'),'-std=c11','-O2','-Wall','-Wextra','-Werror',
                '-I',str(P),str(P/'bb71_project_format.c'),str(P/'bb71_project_journal.c'),
                str(ROOT/'tests/beta71_stage_e_host.c'),'-o',str(exe)],check=True)
            result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr+result.stdout)
            self.assertIn('host-only assertions',result.stdout)
    def test_library_has_no_flash_io(self):
        data=(P/'bb71_project_journal.c').read_text()
        for banned in ('ota_fread','ota_erase','ota_prog','fl_erase','fl_write','fl_prog','flash_erase','flash_write','spi_flash','midi_send','usb_send'):
            self.assertNotIn(banned+'(',data)
    def test_not_linked_to_firmware(self):
        script=(ROOT/'scripts/run-beta71-project-stageE-macos.sh').read_text()
        self.assertNotIn('build_beta699',script)
        self.assertNotIn('build-beta71-project-stageD-macos.sh',script)
        self.assertNotIn('M-UPGRADE',script)
    def test_storage_gate_is_pinned_and_non_mutating(self):
        data=(TOOLS/'beta71_stage_e_storage_gate.py').read_text()
        self.assertIn('7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c',data)
        self.assertIn('NO DEVICE WRITE/ERASE',data)
        self.assertNotIn('.write_bytes(',data)
    def test_compiler_no_string_h_in_embedded_code(self):
        for name in ('bb71_project_journal.c','bb71_project_journal.h','bb71_project_format.c'):
            self.assertNotIn('#include <string.h>',(P/name).read_text())

if __name__=='__main__':unittest.main()
