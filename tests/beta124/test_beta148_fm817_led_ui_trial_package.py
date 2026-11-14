"""Beta148 offline FM817 repackaging guards; no live firmware/device."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta148_fm817_led_ui_trial_package as b


class Beta148OwnerTrial(unittest.TestCase):
    def test_development_candidate_is_bound_to_successful_owner_link(self):
        self.assertEqual(b.OLD,b"FM-1_816")
        self.assertEqual(b.NEW,b"FM-1_817")
        self.assertEqual(b.B147_BYTES,345864)
        self.assertEqual(b.B147_FREE_RAM,10928)
        self.assertEqual(b.B147_GAP,6104)
        self.assertEqual(len(b.B147_SOURCE),64)
        self.assertEqual(len(b.B147_NATIVE),64)
        self.assertNotEqual(b.B147_SOURCE,b.B147_NATIVE)
        self.assertIn("source-"+b.B147_SOURCE,str(b.IN_DIR))
        self.assertEqual(b.fm814.BBD1_SHA,
                         "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")

    def test_staged_retag_changes_only_two_identity_anchors(self):
        # Exercise the version retag independently of encryption/JLFS
        # implementation using mocked read-only in-memory firmware data.
        native=b"before FM-1_816 middle FM-1_816 tail"
        original=bytearray(b"X"*(b.fm816.END+64))
        original[b.fm816.APP:b.fm816.APP+len(native)]=native
        original=bytes(original)
        state={"output":None}
        def parse(payload, identity):
            if identity=="FM-1_816":
                return b"logical", [{"raw":original},{"raw":b"nonflash"}]
            if identity=="FM-1_817":
                self.assertEqual(payload,b"wrapped")
                return b"logical2", [{"raw":state["output"]},
                                     {"raw":b"nonflash"}]
            self.fail("wrong version identity")
        def rewrap(payload, logical, flash, identity):
            self.assertEqual(payload,b"FM816")
            self.assertEqual(logical,b"logical")
            self.assertEqual(identity,"FM-1_817")
            state["output"]=flash
            return b"wrapped"
        with (patch.object(b.fw,"parse",side_effect=parse),
              patch.object(b.fw,"decrypt_flash",side_effect=lambda x:x),
              patch.object(b.fw,"encrypt_flash",side_effect=lambda x:x),
              patch.object(b.fw,"rewrap",side_effect=rewrap),
              patch.object(b.fw,"set_jlfs_crc"),
              patch.object(b.fw,"crc",return_value=0),
              patch.object(b.be,"section_rows",
                           return_value={"app":{"data_crc":0},
                                         "area":{"data_crc":0}})):
            output=b.retag_fm816_fwsc(b"FM816",native)
        self.assertEqual(output,b"wrapped")
        revised=state["output"]
        self.assertEqual(revised[b.fm816.APP:b.fm816.APP+len(native)],
                         native.replace(b.OLD,b.NEW))
        self.assertEqual(revised[:b.fm816.APP],original[:b.fm816.APP])
        self.assertEqual(revised[b.fm816.APP+len(native):],
                         original[b.fm816.APP+len(native):])

    def test_retag_refuses_missing_or_duplicate_anchors(self):
        for raw in (b"FM-1_816 absent-second",
                    b"FM-1_816 FM-1_816 FM-1_816",
                    b"FM-1_817 FM-1_816"):
            with self.subTest(raw=raw):
                with (patch.object(b.fw,"parse",
                                   return_value=(b"meta",[{"raw":raw}])),
                      patch.object(b.fw,"decrypt_flash",
                                   return_value=b"\\x00"*b.fm816.APP+raw)):
                    with self.assertRaises(b.Stop):
                        b.retag_fm816_fwsc(b"fake",raw)

    def test_missing_or_symlinked_input_is_rejected(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"missing.fwsc"
            with self.assertRaises(b.Stop):
                b.read_safe(path)
            path.symlink_to(Path(tmp)/"target")
            with self.assertRaises(b.Stop):
                b.read_safe(path)

    def test_source_is_offline_and_preserves_identity_bank_and_recovery(self):
        source=(ROOT/"scripts/beta148_fm817_led_ui_trial_package.py").read_text()
        required=("fm816.package(parent,native,bank)",
                  "retag_fm816_fwsc(interim,native)",
                  'sha(src)==B147_SOURCE and sha(native)==B147_NATIVE',
                  "sha(bank)==fm814.BBD1_SHA",
                  "guard.safe_write(dest,candidate)",
                  "experimental_power_cut_recovery_test",
                  "firmware_identity")
        for marker in required:
            self.assertTrue(marker in source, "missing packaging gate: "+marker)
        for blocked in ("mido.open_output(", "M-UPGRADE(", "subprocess.run(",
                        "nor_erase(", "ota_fwrite(", "usb_write(",
                        "os.system(", "os.remove("):
            self.assertFalse(blocked in source, "physical action in packager: "+blocked)


if __name__=="__main__":
    unittest.main()
