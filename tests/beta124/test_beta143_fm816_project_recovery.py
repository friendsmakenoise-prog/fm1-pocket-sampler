"""Offline FM816-only project recovery, no physical USB/flash access.

Uses a synthetic BBP1 record and mocked MIDI. Tests separately prove
pre-BEGIN rejection and no Device NOR/FWSC capability in the new helper.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import plistlib
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta143_fm816_ram_restore as target
import install_beta143_fm816_project_recovery_companion as installer

class Port:
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def iter_pending(self):return ()
class MIDI:
    def open_input(self,name):return Port()
    def open_output(self,name):return Port()

def project_record(bank=b"B"*32):
    mix=bytearray(78)
    mix[36+36]=40 # master compressor in-range
    tags=[(1,b"\x01"),(2,b"\x01"),(3,b"\x01"),(4,b"\x01"),
          (5,bytes(mix)),(6,b"\x60\x00"),(7,b"\x01"),
          (8,b"\x01"+b"\x00"*11)]
    body=b"".join(struct.pack("<HH",tag,len(blob))+blob for tag,blob in tags)
    header=bytearray(56)
    header[:4]=b"BBP1"
    struct.pack_into("<HHIII",header,4,1,56,56+len(body),17,0)
    header[20:52]=bank
    struct.pack_into("<H",header,52,8)
    record=header+body
    struct.pack_into("<I",record,16,zlib.crc32(record)&0xffffffff)
    return bytes(record)

class RestoreHost(unittest.TestCase):
    def mocked_device(self,identity="FM-1_816",device_bank=b"B"*32,status_size=0):
        ports=SimpleNamespace(inputs=("FM-1 IN",),outputs=("FM-1 OUT",))
        return (
            patch.object(target.bboy_usb,"list_ports",return_value=ports),
            patch.object(target.bboy_usb,"probe_identity",return_value=identity),
            patch.object(target.bboy_usb,"_mido",return_value=MIDI()),
            patch.object(target.sync,"exchange",return_value=(status_size,device_bank))
        )

    def test_exact_fm816_project_preflight_is_read_only(self):
        checks=self.mocked_device(status_size=480)
        with checks[0],checks[1],checks[2],checks[3] as exchange,\
             patch.object(target.sync,"_upload") as upload:
            res=target.preflight("FM-1 IN","FM-1 OUT",project_record())
            self.assertEqual(res["identity"],"FM-1_816")
            self.assertTrue(res["current_ram_snapshot_present"])
            self.assertFalse(res["nor_write"])
            self.assertTrue(res["write_allowed_only_after_separate_user_confirmation"])
            exchange.assert_called_once()
            self.assertEqual(exchange.call_args.args[2],0x10)
            upload.assert_not_called()

    def test_reject_future_or_other_firmware_before_writes(self):
        for identity in ("FM-1_815","FM-1_817","FM-1_790","FM-1_1000","OTHER",None):
            with self.subTest(identity=identity):
                checks=self.mocked_device(identity)
                with checks[0],checks[1],checks[2],checks[3] as exchange,\
                     patch.object(target.sync,"_upload") as upload:
                    with self.assertRaises(target.Stop):
                        target.send_to_device("FM-1 IN","FM-1 OUT",project_record())
                    upload.assert_not_called()
                    exchange.assert_not_called()

    def test_wrong_device_bank_rejected_without_upload_begin(self):
        checks=self.mocked_device(device_bank=b"C"*32)
        with checks[0],checks[1],checks[2],checks[3] as exchange,\
             patch.object(target.sync,"_upload") as upload:
            with self.assertRaisesRegex(target.Stop,"bank differs"):
                target.send_to_device("FM-1 IN","FM-1 OUT",project_record())
            exchange.assert_called_once()
            upload.assert_not_called()

    def test_corrupted_project_fails_before_opening_ports(self):
        record=bytearray(project_record())
        record[-1]^=1
        with patch.object(target.bboy_usb,"list_ports") as ports,\
             patch.object(target.sync,"_upload") as upload:
            with self.assertRaises(ValueError):
                target.send_to_device("FM-1 IN","FM-1 OUT",bytes(record))
            ports.assert_not_called()
            upload.assert_not_called()

    def test_only_authenticated_existing_ram_upload_is_used_on_matching_bank(self):
        rec=project_record()
        checks=self.mocked_device()
        with checks[0],checks[1],checks[2],checks[3] as exchange,\
             patch.object(target.sync,"_upload") as upload,\
             patch.object(target.sync,"send_to_device") as old_sender,\
             patch.object(target.sync,"_open") as old_open:
            receipt=target.send_to_device("FM-1 IN","FM-1 OUT",rec)
            self.assertEqual(receipt["state"],"RAM song recalled; flash journal NOT modified")
            self.assertFalse(receipt["persistent_project_saved"])
            exchange.assert_called_once()
            upload.assert_called_once()
            args=upload.call_args.args
            self.assertEqual(args[2],rec)
            self.assertEqual(args[3],b"B"*32)
            old_sender.assert_not_called()
            old_open.assert_not_called()

    def test_empty_ram_snapshot_is_allowed_for_recovery(self):
        checks=self.mocked_device(status_size=0)
        with checks[0],checks[1],checks[2],checks[3],\
             patch.object(target.sync,"_upload") as upload:
            receipt=target.send_to_device("FM-1 IN","FM-1 OUT",project_record())
            upload.assert_called_once()
            self.assertIn("RAM",receipt["state"])

    def test_unknown_or_invalid_fx_layout_rejected(self):
        record=project_record()
        info,bank=target.validated_record(record)
        self.assertEqual(info["sections"],list(range(1,9)))
        self.assertEqual(bank,b"B"*32)
        with patch.object(target.fx,"inspect_record",
                          return_value={"fx_section_bytes":99}):
            with self.assertRaisesRegex(target.Stop,"FX"):
                target.validated_record(record)
        self.assertEqual(target.SUPPORTED_WRITE_IDENTITY,"FM-1_816")

    def test_no_flash_or_firmware_update_features(self):
        code=(ROOT/"companion/bboy_beta143_fm816_ram_restore.py").read_text()
        executable=code.split("from __future__ import annotations",1)[1]
        for forbidden in (
            "nor_write(", "erase(", "fl_enter(", "ota_fwrite(",
            "m_upgrade(", "begin_firmware(", "flash_sector(", "mido.open_output(",
        ):
            self.assertNotIn(forbidden,executable)
        self.assertIn("sync._upload(rx,tx,record,bank,progress)",executable)
        self.assertIn("device_bank==bank",executable)


class CompanionUpdateHost(unittest.TestCase):
    def fixture(self,directory):
        source=Path(directory)/"Original 1.3.3.app"
        rt=source/"Contents/Resources/CompanionRuntime"
        rt.mkdir(parents=True)
        exe=source/"Contents/MacOS/Native"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MACNATIVE")
        (source/"Contents/Info.plist").write_bytes(plistlib.dumps({
            "CFBundleName":installer.previous.DISPLAY,
            "CFBundleDisplayName":installer.previous.DISPLAY,
            "CFBundleIdentifier":"io.bboy.fixture"+installer.previous.SUFFIX,
            "CFBundleExecutable":"Native",
        }))
        # Provide 1.3.3 installed UI through exact source-side patches.
        # This simulates our previous installer without requiring macOS.
        ui=(ROOT/"companion/bboy_projectui.py").read_text()
        ui=ui.replace(installer.previous.OLD_IMPORT,
                      installer.previous.NEW_IMPORT,1).replace(
                      installer.previous.OLD_CALL,
                      installer.previous.NEW_CALL,1)
        (rt/installer.UI).write_text(ui)
        (rt/installer.CRATE).write_text('"""Companion 1.3.3"""')
        for file in ("bboy_projectsync.py","bboy_projectfile.py",
                     "bboy_fxproject_783.py","bboy_beta137_project_backup.py",
                     "bboy_usb.py","bboy_beta132_quick_ui.py",
                     "bboy_beta132_quick_compare.py",
                     "bboy_beta130_restore_profile.py",
                     "bboy_beta131_portable_profile.py",
                     "beta126_drum_swap.py","beta110_dx7_swap.py",
                     "beta100_sample_swap.py","beta101_recovery.py",
                     "bboy_beta120_banks.py","bboy_companion.py"):
            (rt/file).write_text("original "+file)
        return source

    def test_installer_keeps_old_backup_and_all_modules_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.fixture(tmp)
            dest=Path(tmp)/"New 1.3.4.app"
            src,dst,meta,changes=installer.inspect(source,dest)
            self.assertEqual((src,dst),(source,dest))
            ui=changes[installer.UI]
            self.assertIn(installer.NEW_WRITE,ui)
            self.assertNotIn(installer.OLD_WRITE,ui)
            self.assertIn(installer.previous.NEW_CALL,ui)
            self.assertIn(installer.NEW_SUCCESS,ui)
            self.assertIn("messagebox.askyesno('Replace FM-1 RAM song?'",ui)
            # Simulate installation without invoking Mac codesign.
            shutil.copytree(source,dest)
            out=installer.runtime(dest)
            for name,data in changes.items():
                (out/name).write_text(data)
            new=dict(meta)
            new["CFBundleIdentifier"]+=installer.SUFFIX
            new["CFBundleName"]=new["CFBundleDisplayName"]=installer.DISPLAY
            (dest/"Contents/Info.plist").write_bytes(plistlib.dumps(new))
            self.assertTrue(installer.verify(src,dest,meta,changes))
            self.assertEqual(
                (installer.runtime(source)/"bboy_beta137_project_backup.py").read_bytes(),
                (out/"bboy_beta137_project_backup.py").read_bytes())
            (out/"bboy_beta137_project_backup.py").write_text("tampered")
            with self.assertRaisesRegex(installer.Stop,"source was modified"):
                installer.verify(src,dest,meta,changes)

    def test_installer_fails_closed_on_unknown_upload_or_existing_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.fixture(tmp);rt=installer.runtime(source)
            old=rt/installer.UI
            old.write_text(old.read_text().replace(
                installer.OLD_WRITE,"send_unverified_project()"))
            with self.assertRaisesRegex(installer.Stop,"read/write flows differ"):
                installer.inspect(source,Path(tmp)/"New.app")
            old.write_text(old.read_text().replace(
                "send_unverified_project()",installer.OLD_WRITE))
            (rt/installer.CLIENT).write_text("unknown")
            with self.assertRaisesRegex(installer.Stop,"helper missing or already present"):
                installer.inspect(source,Path(tmp)/"New.app")

if __name__=="__main__":
    unittest.main()
