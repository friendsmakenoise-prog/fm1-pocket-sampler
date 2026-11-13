"""B143: offline local BBP1 archive / real BBJP two-slot forensic tests."""
from __future__ import annotations

from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import beta143_fm816_project_flash_triage as forensic
from test_beta143_fm816_project_recovery import project_record
import bboy_projectfile


def make_slot(index,record,*,gen=17,header=True,commit=True,bank=None,broken_crc=False):
    result=bytearray([255]*8192)
    if not header:return bytes(result)
    first=bytearray(64)
    first[:4]=b"BBJP"
    first[4]=1
    first[5]=index
    struct.pack_into("<H",first,8,len(record))
    struct.pack_into("<I",first,12,gen)
    crc=zlib.crc32(record)&0xffffffff
    struct.pack_into("<I",first,16,crc^1 if broken_crc else crc)
    first[20:52]=bank if bank is not None else forensic.ACTUAL_BANK
    struct.pack_into("<I",first,60,zlib.crc32(first[:60]))
    result[:64]=first
    result[256:256+len(record)]=record
    if commit:result[128:132]=b"DONE"
    return bytes(result)


class JournalTriage(unittest.TestCase):
    def test_exact_c_bank_fingerprint_has_implicit_zero_last_byte(self):
        self.assertEqual(len(forensic.ACTUAL_BANK),32)
        self.assertEqual(forensic.ACTUAL_BANK[-1],0)
        self.assertEqual(forensic.BASE,0x97000)
        self.assertEqual(forensic.WINDOW,0x4000)

    def test_existing_zip_archive_is_validated_without_modification(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"Recovered Beat.bboyproj"
            data=project_record()
            bboy_projectfile.save_file(path,data)
            before=path.read_bytes()
            song,report=forensic.inspect_project(path)
            self.assertEqual(song,data)
            self.assertTrue(report["format_and_crc_verified"])
            self.assertEqual(report["generation"],17)
            self.assertEqual(report["bbp1_sections"],list(range(1,9)))
            self.assertEqual(path.read_bytes(),before)
            with self.assertRaises(Exception):
                forensic.inspect_project(Path(tmp)/"nope.bboyproj")

    def test_twin_commits_choose_newest_and_match_original_desktop(self):
        song=project_record()
        slot0=make_slot(0,song,gen=17)
        slot1=make_slot(1,song,gen=17)
        check=forensic.inspect_nor(slot0+slot1,song)
        self.assertEqual(check["newest_authenticated_slot"],0)
        self.assertEqual([x["state"] for x in check["slots"]],
                         ["JOURNAL_ENVELOPE_VALID"]*2)
        self.assertTrue(check["slots"][0]["record_matches_desktop_bbp1"])
        self.assertFalse(check["bbp2_rehydration_verified"])
        self.assertFalse(check["live_spi_read_success_verified"])

    def test_corrupt_second_slot_preserves_first_copy(self):
        song=project_record()
        first=make_slot(0,song)
        failures=(
            make_slot(1,song,broken_crc=True),
            make_slot(1,song,commit=False),
            make_slot(1,song,bank=b"X"*32),
            b"\xff"*8192,
        )
        for failed in failures:
            with self.subTest(prefix=failed[:8]):
                state=forensic.inspect_nor(first+failed,song)
                self.assertEqual(state["newest_authenticated_slot"],0)
                self.assertTrue(state["slots"][0]["valid_journal_envelope"])
                self.assertFalse(state["slots"][1]["valid_journal_envelope"])

    def test_foreign_empty_and_uncommitted_media_states(self):
        rec=project_record()
        self.assertEqual(
            forensic.inspect_nor(b"\xff"*16384,rec)["newest_authenticated_slot"],
            None)
        foreign=bytearray([255]*8192)
        foreign[:4]=b"OTHR"
        result=forensic.inspect_nor(bytes(foreign)+b"\xff"*8192,rec)
        self.assertEqual(result["slots"][0]["state"],"FOREIGN_FORMAT")
        self.assertFalse(result["at_least_one_committed_envelope"])
        partial=bytearray(b"\xff"*8192)
        partial[100]=0x00
        state=forensic.inspect_nor(bytes(partial)+b"\xff"*8192,rec)
        self.assertEqual(state["slots"][0]["state"],"FOREIGN_OR_PARTIAL")

    def test_mismatched_desktop_bank_does_not_validate_stored_song(self):
        record=project_record()
        another=project_record(bank=b"C"*32)
        state=forensic.inspect_nor(make_slot(0,record)+b"\xff"*8192,another)
        self.assertEqual(state["slots"][0]["state"],"PROJECT_BANK_MISMATCH")

    def test_full_nor_extracts_only_project_window(self):
        song=project_record()
        full=bytearray([255]*0x100000)
        full[0x97000:0x99000]=make_slot(0,song)
        # Unrelated sample/firmware bytes outside project window are irrelevant.
        full[0x10000:0x10004]=b"TEST"
        data=forensic.inspect_nor(bytes(full),song)
        self.assertEqual(data["newest_authenticated_slot"],0)
        with self.assertRaises(forensic.Stop):
            forensic.inspect_nor(b"\xff"*140,song)

    def test_no_device_flash_write_code(self):
        text=(ROOT/"scripts/beta143_fm816_project_flash_triage.py").read_text()
        for forbidden in (
            "mido.open_output(", "ota_fwrite(", "fl_enter(", "nor_write(",
            "M-UPGRADE(", "write_to_nor(", "lcd_blit(",
        ):
            self.assertNotIn(forbidden,text)

if __name__=="__main__":
    unittest.main()
