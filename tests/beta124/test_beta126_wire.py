"""Beta126 real bounded 0x05 NOR transaction engine host compilation tests."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
FILE=ROOT/"tests/beta124/beta126_drum_receiver_harness.c"
HEADER=ROOT/"hardware/ac791n/project/beta126_drum_wire_core.h"
ADAPTER=ROOT/"hardware/ac791n/project/beta126_drum_firmware.c"

class B126Wire(unittest.TestCase):
    def test_native_host_ram_nor_harness(self):
        cc=shutil.which("cc") or shutil.which("clang")
        if cc is None:self.skipTest("native C compiler not available")
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)/"b126_harness"
            build=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra",
                                   "-Werror","-I",str(HEADER.parent),
                                   str(FILE),"-o",str(output)],
                                  capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stderr)
            done=subprocess.run([str(output)],capture_output=True,
                                text=True,check=True)
            self.assertIn("384 raw programs",done.stdout)
            self.assertIn("3 guarded erases",done.stdout)

    def test_native_adapter_scopes_and_host_wire_namespaces(self):
        src=HEADER.read_text(encoding="utf-8")
        adapt=ADAPTER.read_text(encoding="utf-8")
        self.assertIn("#define B126_BASE 0x0005A000u",src)
        self.assertIn("#define B126_END  0x00092000u",src)
        self.assertIn("static int b126_allowed(",src)
        self.assertIn("!physical_confirmation",src)
        self.assertIn("!idle",src)
        self.assertIn("r->mode=3u",src)
        self.assertIn("b126_sector_crc",src)
        self.assertIn("b126_current_bank",adapt)
        self.assertIn("b126_final_bank",adapt)
        self.assertIn("b126_drum_unmount",adapt)
        self.assertIn("f.may_write=flash_ok?1u:0u",adapt)
        self.assertIn("0x05u",adapt)
        for forbidden in ("B126_BASE 0x000A0000u",
                          "B126_END  0x000DB000u",
                          'frame[3]!=0x03u','frame[3]!=0x04u'):
            self.assertNotIn(forbidden,adapt)

if __name__=="__main__":
    unittest.main()
