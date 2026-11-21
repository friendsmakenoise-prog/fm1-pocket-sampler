"""B175: cold BBP1/BBP2 project-code minsize native review, no device writes."""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta175_fm821_cold_project_minsize_review as b175
import beta174_fm821_control_minsize_review as b174
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

PROJECT=ROOT/"hardware/ac791n/project"

@contextmanager
def configured():
    saved170={k:getattr(b170,k) for k in (
        "CORE","USB06","NEW_ADAPTERS","MARK","DEST","SOURCE_NAME",
        "candidate_source","restore_original","included_core_guards")}
    saved171={k:getattr(b171,k) for k in (
        "CORE","SHARED","USB06","NEW_ADAPTERS","MARK","DEST",
        "SOURCE_NAME","included_core_guards")}
    try:
        b175.configure()
        yield
    finally:
        for k,v in saved170.items():setattr(b170,k,v)
        for k,v in saved171.items():setattr(b171,k,v)

class B175ColdProjectMinsizeTests(unittest.TestCase):
    def test_all_project_code_exactly_recovers_original_after_annotation(self):
        with configured():
            b175.included_core_guards()
            self.assertEqual(sum(len(x[2]) for x in b175.INCLUDES),21)
            for parent,shadow,names in b175.INCLUDES:
                old=(PROJECT/parent).read_text()
                new=(PROJECT/shadow).read_text()
                self.assertNotEqual(old,new)
                self.assertEqual(new.count("__attribute__((minsize))"),len(names))
                recovered=new.replace("static __attribute__((minsize)) ","static ").replace(
                    "__attribute__((minsize)) int ","int ")
                self.assertEqual(old,recovered)

    def test_exact_byte_reversible_original_b164_and_all_four_usb_services(self):
        with configured():
            stub=(
                '#include "beta126_drum_firmware.c"\n'
                '#include "beta101_abc_swap_service.c"\n'
                '#include "bk11k_firmware_service.c"\n'
                '#include "bbp2_compact.c"\n'
                '#include "bb71_project_format.c"\n'
                'if (!(b126_usb_service() || bk11j_usb_service())'
            )
            with (patch.object(b170,"PARENT_C_SHA",base.sha(stub.encode())),
                  patch.object(b170,"guards",return_value=None)):
                after=b175.candidate_source(stub)
                self.assertEqual(b175.restore_original(after),stub)
                self.assertEqual(after.count('#include "'+b174.USB06+'"'),1)
                for _,shadow,_ in b175.INCLUDES:
                    self.assertEqual(after.count('#include "'+shadow+'"'),1)

    def test_unchanged_bbd1_RAM_limits_no_flash_or_device(self):
        self.assertEqual((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM),(4096,3072))
        s=(ROOT/"scripts/beta175_fm821_cold_project_minsize_review.py").read_text()
        self.assertIn("b170.build(link=args.link_review)",s)
        run=s.split("def configure():",1)[1]
        for name in ("mido.open_output(","flash_device(","fw.rewrap(",
                     "fl_erase(","M-UPGRADE("):
            self.assertNotIn(name,run)
        self.assertIn('"physical_writes":False',run)
        self.assertIn('"fwsc_generated":False',run)

    def test_bbp2_original_and_shadow_host_C_compile(self):
        cc=shutil.which("clang") or shutil.which("cc")
        if not cc:self.skipTest("No host C compiler")
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            for name in ("bbp2_compact.c","beta175_bbp2_compact.c",
                         "bb71_project_format.c","beta175_bb71_project_format.c"):
                obj=out/(name+".o")
                p=PROJECT/name
                # Clang/host C compilation catches unknown attributes and
                # syntax or ABI errors in actual included shadow modules.
                proc=subprocess.run(
                    [cc,"-std=c11","-Os","-Wall","-Wextra",
                     "-Wno-unused-function","-I",str(PROJECT),
                     "-c",str(p),"-o",str(obj)],
                    capture_output=True,text=True,timeout=25)
                self.assertEqual(proc.returncode,0,name+": "+proc.stdout+"\n"+proc.stderr)
                self.assertTrue(obj.is_file() and obj.stat().st_size>0)

if __name__=="__main__":
    unittest.main()
