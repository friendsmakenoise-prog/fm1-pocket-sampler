"""B174 pure compiler-attribute experiment; no hardware code/flash changes."""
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
import beta174_fm821_control_minsize_review as b174
import beta172_fm821_restore_lease_reply_review as b172
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
from test_beta172_restore_reply_size import C_REPLIES

@contextmanager
def configured():
    saved171={k:getattr(b171,k) for k in (
        "CORE","SHARED","USB06","NEW_ADAPTERS",
        "MARK","DEST","SOURCE_NAME","included_core_guards")}
    saved170={k:getattr(b170,k) for k in (
        "CORE","USB06","NEW_ADAPTERS","MARK","DEST","SOURCE_NAME",
        "candidate_source","restore_original","included_core_guards")}
    try:
        b174.configure()
        yield
    finally:
        for k,v in saved171.items():setattr(b171,k,v)
        for k,v in saved170.items():setattr(b170,k,v)

class B174ControlMinsizeTests(unittest.TestCase):
    def test_all_shadow_changes_are_only_compiler_attributes(self):
        with configured():
            b174.included_core_guards()
            p=ROOT/"hardware/ac791n/project"
            for old,new in zip(
                b174.ORIGINAL_ADAPTERS,b174.ADAPTERS
            ):
                self.assertEqual(
                    b174.undo_minsize((p/new).read_text()),
                    (p/old).read_text()
                )
            self.assertIn("b170_physical_chord()",(p/b174.USB06).read_text())
            self.assertIn("b170_observe_readback",
                          (p/b174.SHARED).read_text())

    def test_SOFF_source_reversal_and_protected_audio_hook_unchanged(self):
        with configured():
            stub=(
                '#include "beta126_drum_firmware.c"\n'
                '#include "beta101_abc_swap_service.c"\n'
                '#include "bk11k_firmware_service.c"\n'
                'if (!(b126_usb_service() || bk11j_usb_service())'
            )
            with (patch.object(b170,"PARENT_C_SHA",base.sha(stub.encode())),
                  patch.object(b170,"guards",return_value=None)):
                new=b171.candidate_source(stub)
                self.assertEqual(b171.restore_original(new),stub)
                self.assertEqual(new.count('#include "'+b174.USB06+'"'),1)
                for f in b174.ADAPTERS:
                    self.assertEqual(new.count('#include "'+f+'"'),1)

    def test_original_resource_budgets_no_device_or_flash_outputs(self):
        self.assertEqual((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM),(4096,3072))
        script=(ROOT/"scripts/beta174_fm821_control_minsize_review.py").read_text()
        self.assertIn("b170.build(link=args.link_review)",script)
        active=script.split("def configure():",1)[1]
        for prohibited in ("mido.open_output(","fl_erase(","fw.rewrap(",
                           "flash_device(","usb.core.find("):
            self.assertNotIn(prohibited,active)
        self.assertIn('"physical_writes":False',active)
        self.assertIn('"firmware_package_generated":False',active)

    def test_C_lease_state_machine_unchanged_under_minsize_attributes(self):
        cc=shutil.which("clang") or shutil.which("cc")
        if not cc:self.skipTest("No C compiler")
        source=C_REPLIES.replace(
           '#include "beta171_restore_lease_core.h"',
           '#include "beta174_restore_lease_core.h"').replace(
           '#include "beta172_restore_shared.h"',
           '#include "beta174_restore_shared.h"')
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"check.c";out=Path(d)/"check"
            f.write_text(source)
            command=[cc,"-std=c11","-Os","-Wall","-Wextra","-Werror",
                     "-Wno-unused-function","-I",
                     str(ROOT/"hardware/ac791n/project"),str(f),"-o",str(out)]
            x=subprocess.run(command,capture_output=True,text=True,timeout=40)
            self.assertEqual(x.returncode,0,x.stdout+"\n"+x.stderr)
            result=subprocess.run([str(out)],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stdout+"\n"+result.stderr)

if __name__=="__main__":
    unittest.main()
