"""FM813 generated-include provenance tests: pure host, no JieLi or device.

The FM812 DX7+Bass bank validator is built beside its generated .c.
When FM813 is linked from a different folder the same file MUST be
copied there, pinned byte-for-byte to the verified FM812 builder and
its existing review report. Never silently regenerate a different
validator or change the owner-proven parent.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta123_fm812_with_bass as b123

p=ROOT/"scripts/beta124_fm813_readonly_drum_bridge.py"
spec=importlib.util.spec_from_file_location("fm813_stage_test",p)
bridge=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=bridge
spec.loader.exec_module(bridge)

class StageVerifiedFM812Validator(unittest.TestCase):
    def fixture(self,base):
        root=Path(base)
        core=root/"hardware/ac791n/project/bk11b_bank.c"
        core.parent.mkdir(parents=True)
        core.write_bytes((ROOT/"hardware/ac791n/project/bk11b_bank.c").read_bytes())
        body=b123.validator(core.read_text()).encode()
        parent=root/b123.OUT
        parent.mkdir(parents=True)
        (parent/b123.INCLUDE).write_bytes(body)
        report={"generated_bk11_validator_sha256":
                hashlib.sha256(body).hexdigest()}
        (parent/"Beta123_Bass_Review_Report.json").write_text(json.dumps(report))
        output=root/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"
        output.mkdir(parents=True)
        include='#include "'+b123.INCLUDE+'"\n'
        return root,output,parent,body,include

    def test_stage_verified_dependency_and_idempotent_second_read(self):
        with tempfile.TemporaryDirectory() as temp:
            root,out,parent,body,src=self.fixture(temp)
            h=bridge.stage_fm812_validator(root,out,src)
            self.assertEqual(h,hashlib.sha256(body).hexdigest())
            self.assertEqual((out/b123.INCLUDE).read_bytes(),body)
            self.assertEqual((parent/b123.INCLUDE).read_bytes(),body)
            self.assertEqual(bridge.stage_fm812_validator(root,out,src),h)

    def test_reject_missing_duplicate_or_mutated_parent_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root,out,parent,body,src=self.fixture(temp)
            with self.assertRaisesRegex(bridge.Stop,"exactly one"):
                bridge.stage_fm812_validator(root,out,"")
            with self.assertRaisesRegex(bridge.Stop,"exactly one"):
                bridge.stage_fm812_validator(root,out,src+src)
            changed=bytearray(body)
            changed[0]^=1
            (parent/b123.INCLUDE).write_bytes(bytes(changed))
            with self.assertRaisesRegex(bridge.Stop,"differs"):
                bridge.stage_fm812_validator(root,out,src)

    def test_reject_missing_authentication_and_stale_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root,out,parent,body,src=self.fixture(temp)
            bridge.stage_fm812_validator(root,out,src)
            (out/b123.INCLUDE).write_bytes(body+b"changed")
            with self.assertRaisesRegex(bridge.Stop,"refusing overwrite"):
                bridge.stage_fm812_validator(root,out,src)
            (out/b123.INCLUDE).write_bytes(body)
            (parent/"Beta123_Bass_Review_Report.json").write_text(
                json.dumps({"generated_bk11_validator_sha256":"not-the-sha"}))
            with self.assertRaisesRegex(bridge.Stop,"does not authenticate"):
                bridge.stage_fm812_validator(root,out,src)

if __name__=="__main__":
    unittest.main()
