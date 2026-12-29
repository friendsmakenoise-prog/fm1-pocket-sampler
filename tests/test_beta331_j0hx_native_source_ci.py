"""B331 fail-closed source, source-only owner archive and PI32 cap gates.

Linux/macOS CI does NOT contain owner custom ZIPs/JieLi SDK; full native
acceptance explicitly requires the owner's SHA-pinned native archive and Mac.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta331_j0hx_native_compact_dualcore_pretrial_review as b331

class B331Source(unittest.TestCase):
    def test_every_original_archive_is_exactly_pinned(self):
        want={
          "b313":"80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32",
          "b323":"9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264",
          "b326":"327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"}
        self.assertEqual({k:v[1] for k,v in b331.INPUTS.items()},want)
        self.assertEqual(b331.B330_ARCHIVE_SHA,
            "9dca0514df221e8cd25458c763bad96e2dbc9c2db3d544b4f83ac7333bbe8031")
        self.assertEqual(b331.ORIGINAL_EXE_LIMIT,185180)
        self.assertEqual(b331.REFERENCE_PARENT_BYTES,182360)
        self.assertEqual(b331.B330_JOIN_HEADER_SHA,
              "51a1cd2b4eb87309386b89dc2acff8521ee590efead9838d5c595923149bcf1e")
        self.assertEqual(b331.B330_J0HX_OVERLAY_SHA,
              "fba48b5715f817c4796d4704b45553d2df9853266b200464640b2f7ab3d7ce7a")
        self.assertNotIn(".fwsc",b331.OUTPUT)

    def test_real_9_calls_and_45_musical_hashes_required_before_pass(self):
        s=(ROOT/"scripts/beta331_j0hx_native_compact_dualcore_pretrial_review.py").read_text()
        for term in ("b313_original_native(out,original,prereq)",
             'b330.patch_header(staged_header)', 'b322.patch(staged_main,"signed32")',
             'b314.native_overlay(', 'optimize="-Oz"',
             'b313.emulate=emulator_modified', 'b314.emulator(',
             'b308.compare(old,actual)', 'sum(len(x) for x in equal.values())==45',
             'parallel_digest_fault', 'fault["words"]["first_failure"]==6',
             "len(candidate)<=ORIGINAL_EXE_LIMIT",
             'sum(v["replacement"]=="bb903_text" for v in hooks)==2',
             'len(selected)==7', 'original_20_byte_transport_link',
             'linked["native_static_free_ram_bytes"]==5856',
             'if key not in ("status","guards_pass",',
             'no_FWSC=True', 'firmware_generated=False',
             'hardware_trial_approved=False','device_access=False'):
            self.assertIn(term,s)
        self.assertNotIn("import mido",s)
        self.assertNotIn("import serial",s)
        self.assertNotIn("M-UPGRADE/",s)

    def test_missing_trusted_source_never_falls_back_to_unpinned(self):
        with tempfile.TemporaryDirectory() as temp:
            corrupt=Path(temp)/b331.INPUTS["b326"][0]
            corrupt.write_bytes(b"looks like B326 but not exact")
            with self.assertRaisesRegex(ValueError,"SHA-pinned"):
                b331.locate("b326",corrupt)

    def test_actual_4_archive_source_only_when_owner_inputs_exist(self):
        directories=[ROOT/"hardware/ac791n/build",Path.home()/"Downloads",
                     Path("/mnt/data")]
        found={}
        for label,(name,digest) in b331.INPUTS.items():
            paths=[d/name for d in directories]
            paths+=list((ROOT/"hardware/ac791n/build").glob("B3*/"+name))
            matches=[p for p in paths if p.is_file() and
                     hashlib.sha256(p.read_bytes()).hexdigest()==digest]
            if not matches:self.skipTest("exact owner B313/B323/B326/B330 ZIPs absent in CI")
            found[label]=matches[0]
        with b331.safezip(found["b313"]) as z313, \
             b331.safezip(found["b323"]) as z323, \
             b331.safezip(found["b326"]) as z326:
            data=b331.authenticate(z313,z323,z326)
            self.assertEqual(hashlib.sha256(data["main_source"]).hexdigest(),
                             b331.B323_MAIN_SHA)
            self.assertEqual(hashlib.sha256(data["join_header"]).hexdigest(),
                             b331.B330_JOIN_HEADER_SHA)
            self.assertEqual(hashlib.sha256(data["join_overlay"]).hexdigest(),
                             b331.B330_J0HX_OVERLAY_SHA)
            self.assertEqual(len(data["original_hooks"]),9)
            # Optional original B330 ZIP is extra provenance, not required
            # to build the new target. Its source mismatch must still STOP.
            old330=Path("/mnt/data")/b331.B330_ARCHIVE_NAME
            if old330.is_file() and hashlib.sha256(old330.read_bytes()).hexdigest()==b331.B330_ARCHIVE_SHA:
                with b331.safezip(old330) as z330:
                    also=b331.authenticate(z313,z323,z326,z330)
                    self.assertEqual(data["join_header"],also["join_header"])
                    corrupted=bytearray(z330.read("b265_live_B330_J0HX_REVIEW_ONLY.c"))
                    corrupted[0]^=1
                    class BadB330:
                        def read(self,n):
                            if n=="b265_live_B330_J0HX_REVIEW_ONLY.c":
                                return bytes(corrupted)
                            return z330.read(n)
                    with self.assertRaisesRegex(ValueError,"optional original B330 ZIP"):
                        b331.authenticate(z313,z323,z326,BadB330())

if __name__=="__main__":
    unittest.main()
