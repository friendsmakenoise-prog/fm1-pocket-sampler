"""B178 FM821 read-only recovery and flash ownership tests (host only).

Tests fail closed for wrong archive identity, partial custom BBD1 copies,
corrupt bank metadata, and interrupted simulated CRC-neutral sector writes.
No device I/O, USB/MIDI and NO FWSC packaging.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import io
import json
import sys
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta178_fm821_recovery_feasibility as r
import bboy_beta124_drum_bank as drums

def synthetic_bank():
    kit=drums.Kit(tuple(bytes([i+1])*n for i,n in
                         enumerate(drums.ORIGINAL_LENGTHS)))
    return drums.image_from_kit(kit)

class B178ReadOnlyRecoveryTests(unittest.TestCase):
    def test_original_flash_geometry_bank_inside_app(self):
        v=r.layout()
        self.assertEqual((r.FLASH,r.APP,r.CFG),(0x93000,0x4120,0x920dc))
        self.assertEqual((r.BANK,r.BANK_END,r.BANK_BYTES),(0x5a000,0x92000,229376))
        self.assertEqual(v["bbd1_4KiB_sectors"],56)
        self.assertEqual(v["tail_after_BBD1_bytes"],220)
        self.assertEqual(v["BBD1_is_independent_of_bootloader_managed_app"],False)
        self.assertEqual((r.MIN_GAP,r.MIN_RAM),(4096,3072))

    def test_native_hash_pins_and_exact_size_delta(self):
        self.assertEqual(r.PINS["B176"][-1],347152)
        self.assertEqual(r.PINS["B177"][-1],158656)
        self.assertEqual(r.PINS["B176"][-1]-r.PINS["B177"][-1],188496)
        for version in ("B176","B177"):
            self.assertEqual(len(r.PINS[version][1]),64)
            self.assertEqual(len(r.PINS[version][2]),64)
            self.assertEqual(len(r.PINS[version][3]),64)

    def test_bad_fake_native_archive_fails_closed(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"wrong.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr(r.PINS["B177"][0],b"not the original B177 linked C")
                z.writestr("StageBK9_FM808_APP_LINK_ONLY.bin",b"X")
                z.writestr("StageBK9_FM808_REVIEW_ONLY.elf",b"Y")
                z.writestr("receipt.json",json.dumps({"flash_approved":True}))
            with self.assertRaisesRegex(r.Stop,"input not exact|SHA|drift|native"):
                r.native_review(p,"B177")

    def test_custom_bank_backup_requires_two_different_matching_files(self):
        with TemporaryDirectory() as d:
            a=Path(d)/"a.bbd1";b=Path(d)/"b.bbd1"
            good=synthetic_bank()
            a.write_bytes(good);b.write_bytes(good)
            result=r.custom_copies(a,b)
            self.assertTrue(result["two_matching_files"])
            self.assertFalse(result["device_readback_verified"])
            self.assertFalse(result["installed_custom_bank_preserved"])
            self.assertEqual(result["backup_BBD1"]["pads"],16)
            with self.assertRaisesRegex(r.Stop,"two backup copies must be separate"):
                r.custom_copies(a,a)
            with self.assertRaisesRegex(r.Stop,"BOTH"):
                r.custom_copies(a,None)
            b.write_bytes(good[:-1]+bytes([good[-1]^1]))
            with self.assertRaisesRegex(r.Stop,"backups differ"):
                r.custom_copies(a,b)

    def test_corrupted_or_unformatted_bank_denied(self):
        good=synthetic_bank()
        self.assertEqual(r.validated_bbd1(good)["pads"],16)
        bad=bytearray(good);bad[8192]^=1
        with self.assertRaises((r.Stop,ValueError,RuntimeError)):
            r.validated_bbd1(bytes(bad))
        with self.assertRaisesRegex(r.Stop,"not an intact decrypted"):
            r.validated_bbd1(b"\xff"*r.BANK_BYTES)

    def test_synthetic_power_cut_shows_invalid_intermediate_app_crc(self):
        result=r.simulate_power_cut()
        self.assertTrue(result["simulation_only"])
        self.assertTrue(result["original_and_final_app_crc_match"])
        self.assertTrue(result["some_interrupted_states_fail_stored_app_crc"])
        self.assertFalse(result["real_bootloader_behaviour_proven"])
        self.assertFalse(result["rollback_journal_or_second_app_copy_exists"])
        indices=result["sector_write_order_audio_first_metadata_last"]
        self.assertTrue(all(i>=2 for i in indices[:-2]))
        self.assertEqual(indices[-2:],[0,1])
        self.assertFalse(
            result["power_cut_during_first_sector"][0]["original_stored_app_crc16_matches"])
        self.assertTrue(
            result["power_cut_after_each_sector"][-1]["original_stored_app_crc16_matches"])

    def test_untrusted_firmware_cannot_be_accepted_without_identity(self):
        with self.assertRaisesRegex(r.Stop,"exact 8-character identity"):
            r.existing_fwsc("anything.fwsc","FM1_UNKNOWN")
        with TemporaryDirectory() as d:
            p=Path(d)/"invalid.fwsc"
            p.write_bytes(b"not a firmware")
            with self.assertRaises((r.Stop,ValueError,RuntimeError)):
                r.existing_fwsc(p,"FM-1_821")

    def test_default_is_not_release_or_install_authorisation(self):
        args=argparse.Namespace(b176_native=None,b177_native=None,
            factory_bbdk=None,current_bbd1_a=None,current_bbd1_b=None,
            fwsc=None,identity=None,simulate=False)
        report=r.audit(args)
        self.assertFalse(report["firmware_installation_permitted"])
        self.assertFalse(report["device_access"])
        self.assertFalse(report["fwsc_generated"])
        self.assertFalse(report["physical_flash_writes"])
        self.assertFalse(report["full_image_recovery_proven"])
        self.assertFalse(report["owner_custom_drum_bank_and_project_preserved"])
        self.assertIn("DO NOT FLASH",report["decision"])

    def test_entrypoint_is_read_only(self):
        script=(ROOT/"scripts/beta178_fm821_recovery_feasibility.py").read_text()
        for forbidden in (
            "mido.open_output(","usb.core.find(","fw.rewrap(",
            "flash_device(","fl_erase(","ota_fwrite(",".write_bytes(",
            ".open('wb')",".open(\"wb\")"
        ):
            self.assertNotIn(forbidden,script)
        self.assertIn("print(json.dumps(audit(args)",script)

if __name__=="__main__":
    unittest.main()
