"""Independent FM814 audit full UFW/JLFS synthetic roundtrip.

This is NOT a hardware or owner FWSC test. Build a synthetic FM813
package based on authenticated FM793 file geometry, insert the exact
original 16 ROM audio byte-arrays into the synthetic app and a one-Kick
BBD1 bank. Then independently audit a transformed FM814 UFW and reject
a corrupted revision.
"""
from __future__ import annotations
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import beta124_fm814_distinct_identity as version
import beta124_fm814_independent_preflight as reviewer
import test_fm814_distinct_identity as fixtures

class IndependentFM814PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.FM814IdentityOnlyTests.setUpClass()
        cls.fixture=fixtures.FM814IdentityOnlyTests()

    def test_independent_audit_exact_one_kick_and_no_unauthorized_change(self):
        source=self.fixture
        fake_plain=source.fake_fm813_plain()
        f813=fw.rewrap(source.original,source.parent_logical,
                       fw.encrypt_flash(fake_plain),"FM-1_813")
        oldsha=version.sha(f813)
        banksha=version.sha(source.bank)
        factorysha=version.sha(source.original)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            prior=root/"hardware/ac791n/build/beta124_fm813_readonly_drum_bridge"
            reviewed=root/"hardware/ac791n/build/beta124_fm814_distinct_identity"
            baseline=root/"hardware/ac791n/build/beta123_dx7_bass_nor"
            ref=root/"hardware/ac791n/reference"
            for f in (prior,reviewed,baseline,ref):
                f.mkdir(parents=True)
            (prior/"BBOY_Beta_1_2_4_FM-1_813_DRUM_APP_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc").write_bytes(f813)
            (baseline/"BBOY_Beta_1_2_3_FM-1_812_DX7_BASS_NOR_REVIEW_ONLY_DO_NOT_FLASH.fwsc").write_bytes(source.original)
            shutil.copyfile(ROOT/"hardware/ac791n/reference/FM793_verified_source.c",
                            ref/"FM793_verified_source.c")
            with patch.object(version,"OLD_SHA",oldsha),\
                 patch.object(version,"FM812_SHA",factorysha),\
                 patch.object(version,"BBD1_SHA",banksha):
                f814,report=version.package_from_fm813(f813)
                fwsc=reviewed/version.FILENAME
                fwsc.write_bytes(f814)
                (reviewed/version.REPORT).write_text(json.dumps(report))
                result=reviewer.check(root)
                self.assertEqual(result["fm814_sha256"],version.sha(f814))
                self.assertEqual(result["custom_image_sha256"],banksha)
                self.assertTrue(result["original_roms_preserved"])
                self.assertFalse(result["flash_approved"])
                bad=bytearray(f814);bad[0]^=1;fwsc.write_bytes(bad)
                with self.assertRaises((RuntimeError,ValueError)):
                    reviewer.check(root)

if __name__=="__main__":
    unittest.main()
