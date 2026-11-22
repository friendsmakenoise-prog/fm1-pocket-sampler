"""B179 FM821 sound backup: host-only safety and exact double-read parity.

Exercise the actual BBD1 56-sector encoder and existing legacy validators,
but NEVER connect to MIDI or issue hardware writes in CI.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta179_fm821_readonly_backup as mod
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_wire as wire
import stageaz_fwsc as fw

class B179ReadonlyBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit=drums.Kit(tuple(bytes([i+1])*n for i,n in
                             enumerate(drums.ORIGINAL_LENGTHS)))
        cls.plain=drums.image_from_kit(kit)
        raw=bytearray()
        for offset in range(0,len(cls.plain),32):
            address=wire.BASE+offset
            seed=fw.KEY^((address-0x4000)>>2)
            raw.extend(fw.crypt(cls.plain[offset:offset+32],seed))
        cls.raw=bytes(raw)
        assert len(cls.raw)==wire.SIZE

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)
        self.dx7=b"\x47"*8192
        self.fake_bass=patch.object(
            mod.bass,"inspect_bank",
            return_value={"dx7_voices":50,"bass_voices":10})
        self.fake_bass.start()
        self.addCleanup(self.fake_bass.stop)
        self.samples={
            "A":b"\x17"*76800,
            "B":b"\x22"*76800,
            "C":b"\x31"*76800,
        }
        self.reads={}
        self.dx7_reads=0
        self.sector_reads={}
        def sample(slot):
            self.reads[slot]=self.reads.get(slot,0)+1
            return self.samples[slot]
        def dx7():
            self.dx7_reads+=1
            return self.dx7
        def drum(idx):
            self.sector_reads[idx]=self.sector_reads.get(idx,0)+1
            return self.raw[idx*4096:(idx+1)*4096]
        self.sample_reader=sample
        self.dx7_reader=dx7
        self.drum_reader=drum

    def capture(self):
        return mod.capture_from_readers(
            self.sample_reader,self.dx7_reader,self.drum_reader)

    def test_fm821_all_56_encrypted_nor_sectors_roundtrip(self):
        self.assertEqual(mod.legacy.decrypt_drum_raw(self.raw),self.plain)
        data=self.capture()
        self.assertEqual({k:self.reads[k] for k in "ABC"},
                         {"A":2,"B":2,"C":2})
        self.assertEqual(self.dx7_reads,2)
        self.assertEqual(len(self.sector_reads),56)
        self.assertTrue(all(v==2 for v in self.sector_reads.values()))
        self.assertTrue(data["read_only_double_read_confirmed"])
        self.assertEqual(len(mod.validate(data).samples),16)
        self.assertEqual(data["firmware_identity"],"FM-1_821")

    def test_save_then_reopen_nonoverwriting_fm821_full_sound_profile(self):
        data=self.capture()
        t=datetime(2026,11,21,19,0,0,tzinfo=timezone.utc)
        one=mod.save_snapshot(self.path,"My FM821 Kit",data,now=t)
        self.assertTrue(one.is_dir())
        manifest=mod.verify_snapshot(one)
        self.assertEqual(manifest["device_identity"],"FM-1_821")
        self.assertFalse(manifest["project_snapshot_included"])
        self.assertFalse(manifest["full_flash_bootloader_included"])
        self.assertFalse(manifest["firmware_and_drum_recovery_approved"])
        self.assertEqual(len(manifest["files"]),7)
        self.assertEqual((one/"drums.bbd1").read_bytes(),self.plain)
        self.assertEqual((one/"drums_raw_encrypted.bin").read_bytes(),self.raw)
        self.assertEqual(len(mod.four.verify_archive(one)["slots"]),3)
        with self.assertRaisesRegex(mod.Stop,"already exists"):
            mod.save_snapshot(self.path,"My FM821 Kit",data,now=t)
        second=mod.save_snapshot(self.path,"My FM821 Kit",data,
                                 now=t+timedelta(minutes=1))
        self.assertNotEqual(one,second)
        self.assertTrue(mod.verify_snapshot(second))

    def test_rejects_corrupt_drum_or_missing_sound_bank(self):
        data=self.capture()
        broken=bytearray(data["drums"]);broken[8192]^=1
        with self.assertRaises((mod.Stop,ValueError)):
            mod.validate(dict(data,drums=bytes(broken)))
        with self.assertRaises(mod.Stop):
            mod.validate(dict(data,drum_raw=self.raw[:-32]))
        with self.assertRaises(mod.Stop):
            mod.validate(dict(data,samples={**self.samples,"B":None}))
        with self.assertRaises(mod.Stop):
            mod.validate(dict(data,firmware_identity="FM-1_816"))
        with self.assertRaises(mod.Stop):
            mod.validate(dict(data,read_only_double_read_confirmed=False))

    def test_double_read_mismatch_stops_before_any_backup(self):
        def sample(slot):
            result=self.sample_reader(slot)
            if slot=="B" and self.reads[slot]==2:
                return result[:-1]+bytes([result[-1]^1])
            return result
        with self.assertRaisesRegex(mod.Stop,"sample B"):
            mod.capture_from_readers(sample,self.dx7_reader,self.drum_reader)
        self.assertFalse((self.path/mod.MARKER).exists())
        self.assertFalse((self.path/"profiles").exists())
        self.reads={}
        def sector(idx):
            data=self.drum_reader(idx)
            if idx==21 and self.sector_reads[idx]==2:
                return data[:-1]+bytes([data[-1]^1])
            return data
        with self.assertRaisesRegex(mod.Stop,"sector 21"):
            mod.capture_from_readers(self.sample_reader,self.dx7_reader,sector)
        self.assertFalse(list(self.path.iterdir()))

    def test_rejects_changed_saved_data_symlinks_and_existing_user_folder(self):
        data=self.capture()
        snap=mod.save_snapshot(self.path,"Main",data)
        corrupted=snap/"A.ulaw"
        corrupted.write_bytes(b"Z"*76800)
        with self.assertRaisesRegex(mod.Stop,"checksum mismatch"):
            mod.verify_snapshot(snap)
        corrupt_base=self.path/"foreign"
        corrupt_base.mkdir()
        foreign=corrupt_base/"My Song.bboyproj"
        foreign.write_bytes(b"keep my original song")
        with self.assertRaisesRegex(mod.Stop,"not empty"):
            mod.save_snapshot(corrupt_base,"Main",data)
        self.assertEqual(foreign.read_bytes(),b"keep my original song")
        with self.assertRaises(mod.Stop):
            mod.save_snapshot(self.path,"../escape",data)

    def test_rejects_nonread_drum_opcode_before_transmit(self):
        class M:
            def Message(self,*a,**k):
                raise AssertionError("A forbidden packet was transmitted")
        with self.assertRaisesRegex(mod.Stop,"non-READ drum command"):
            mod._drum_read_exchange(None,None,M(),wire.BEGIN,3)
        with self.assertRaisesRegex(mod.Stop,"non-READ drum command"):
            mod._drum_read_exchange(None,None,M(),wire.DATA,3)
        self.assertEqual(mod.ALLOWED_DRUM_OPERATIONS,
                         frozenset((wire.CAPS,wire.READ)))

    def test_connected_wrong_identity_refused_before_mido_transport(self):
        ports=SimpleNamespace(inputs=("FM-1",),outputs=("FM-1",))
        with patch.object(mod.usb,"list_ports",return_value=ports),\
             patch.object(mod.usb,"probe_identity",return_value="FM-1_816"),\
             patch.object(mod.usb,"_mido",side_effect=AssertionError(
                 "identity must STOP before opening Midi")):
            with self.assertRaisesRegex(mod.Stop,"not installed FM821"):
                mod.read_connected("FM-1")

    def test_no_firmware_package_no_mflasher_no_bootloader_changes(self):
        path=ROOT/"companion/bboy_beta179_fm821_readonly_backup.py"
        source=path.read_text()
        self.assertNotIn("import mflasher",source)
        self.assertNotIn("mflasher.",source)
        self.assertNotIn("import m_flasher",source)
        self.assertNotIn("fw.rewrap(",source)
        self.assertNotIn("ota_fwrite(",source)
        self.assertNotIn("flash_device(",source)
        self.assertNotIn("drum.send(",source)
        self.assertNotIn("abc.send(",source)
        self.assertNotIn("dx7.send(",source)
        self.assertIn('IDENTITY="FM-1_821"',source)
        self.assertIn("PROJECTS_INCLUDED=False",source)
        self.assertIn("FULL_COMPANION_UI_WIRED=False",source)

if __name__=="__main__":
    unittest.main()
