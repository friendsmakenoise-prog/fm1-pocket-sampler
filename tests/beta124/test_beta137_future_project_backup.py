"""Offline regression of firmware-independent READ-ONLY project backup.

No real USB/MIDI, no project upload, no firmware package. The real BBP1
project validator is used on all reply streams.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import plistlib
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta137_project_backup as future
import install_beta137_future_project_backup_companion as installer

class Port:
    def __enter__(self):return self
    def __exit__(self,*exc):return False
    def iter_pending(self):return ()

class Mido:
    def open_input(self,name):return Port()
    def open_output(self,name):return Port()

def valid_record():
    bank=b"P"*32
    mix=bytearray(78)
    mix[36+36]=40  # global compressor lower bound
    tags=[(1,b"\0"),(2,b"\0"),(3,b"\0"),(4,b"\0"),
          (5,bytes(mix)),(6,b"\0"),(7,b"\0"),(8,b"\x01"+b"\0"*11)]
    body=b"".join(struct.pack("<HH",k,len(v))+v for k,v in tags)
    header=bytearray(56)
    header[:4]=b"BBP1"
    struct.pack_into("<HHIII",header,4,1,56,56+len(body),1,0)
    header[20:52]=bank
    struct.pack_into("<H",header,52,len(tags))
    raw=header+body
    struct.pack_into("<I",raw,16,zlib.crc32(raw)&0xffffffff)
    return bytes(raw),bank

def fake_sync_exchange(data,bank,seen,*,corrupt=None):
    def exchange(rx,tx,op,nonce,index=None):
        seen.append((op,index))
        if op==0x10:return len(data),bank
        if op!=0x11:raise AssertionError("never send an upload")
        actual=data[index*32:(index+1)*32].ljust(32,b"\0")
        if corrupt=="crc" and index==0:
            actual=bytes([actual[0]^1])+actual[1:]
        if corrupt=="order" and index==0:
            return 1,actual
        if corrupt=="chunk" and index==0:
            return index,actual[:4]
        return index,actual
    return exchange

class FutureProjectReadOnly(unittest.TestCase):
    def backup(self,identity="FM-1_816",after=None,corrupt=None,bank=None):
        record,good_bank=valid_record()
        seen=[]
        ports=SimpleNamespace(inputs=("FM-1 IN",),outputs=("FM-1 OUT",))
        with patch.object(future.bboy_usb,"list_ports",return_value=ports), \
             patch.object(future.bboy_usb,"probe_identity",
                          side_effect=[identity,after or identity]), \
             patch.object(future.bboy_usb,"_mido",return_value=Mido()), \
             patch.object(future.sync,"exchange",
                          side_effect=fake_sync_exchange(
                              record,good_bank if bank is None else bank,seen,
                              corrupt=corrupt)):
            try:
                got,device_bank=future.get_from_device("FM-1 IN","FM-1 OUT")
                return got,device_bank,record,good_bank,seen
            finally:
                self.assertTrue(all(op in (0x10,0x11) for op,_ in seen))
    def test_fm816_saves_exact_bytes_without_upload_begin(self):
        rec,bank,original,expected,seen=self.backup()
        self.assertEqual(rec,original)
        self.assertEqual(bank,expected)
        self.assertEqual(seen[0],(0x10,None))
        self.assertEqual([x[1] for x in seen[1:]],list(range(len(seen)-1)))
        self.assertNotIn(0x12,[x[0] for x in seen])
        self.assertNotIn(0x13,[x[0] for x in seen])
        self.assertNotIn(0x14,[x[0] for x in seen])
    def test_future_new_firmware_saves_same_project_schema(self):
        for fw in ("FM-1_817","FM-1_932","FM-1_1000","FM-1_12345"):
            with self.subTest(fw=fw):
                rec,bank,old,expected,_=self.backup(identity=fw)
                self.assertEqual(rec,old)
                self.assertEqual(bank,expected)
    def test_fails_closed_on_foreign_or_malformed_identity(self):
        for fw in ("OTHER", "FM-1_XYZ", "FM-1_99", "FM-1_816\x00","FM-2_816"):
            with self.subTest(fw=fw),self.assertRaisesRegex(ValueError,"unfamiliar"):
                self.backup(identity=fw)
    def test_identity_cannot_change_mid_capture(self):
        with self.assertRaisesRegex(RuntimeError,"identity changed"):
            self.backup(after="FM-1_817")
    def test_bad_bank_or_corrupt_bbp1_record_rejected(self):
        with self.assertRaisesRegex(ValueError,"bank SHA"):
            self.backup(bank=b"Z"*32)
        with self.assertRaises(ValueError):
            self.backup(corrupt="crc")
    def test_order_and_length_must_match(self):
        for error in ("order","chunk"):
            with self.subTest(error=error),self.assertRaisesRegex(ValueError,"data block"):
                self.backup(corrupt=error)
    def test_read_opcode_gate_rejects_every_write_command(self):
        for op in (0x12,0x13,0x14,0x15,0x05,0x01,0x00):
            with self.subTest(op=op),self.assertRaisesRegex(ValueError,"READ"):
                future._read_only_exchange(None,None,op,7)
    def test_offline_source_does_not_depend_on_legacy_allowlist(self):
        path=ROOT/"companion/bboy_beta137_project_backup.py"
        text=path.read_text().split("from __future__ import annotations",1)[1]
        self.assertNotIn("sync._open(",text)
        self.assertNotIn("sync._upload(",text)
        self.assertNotIn("sync.send_to_device(",text)
        self.assertIn("sync.parse_bbp1(record, bank)",text)
        self.assertIn("fx.inspect_record(record, parsed[\"sections\"])",text)

class CompleteCompanionNoOverwrite(unittest.TestCase):
    def fixture_app(self,dir):
        source=Path(dir)/"B-Boy Companion 1.3.2 Quick Compare.app"
        rt=source/"Contents/Resources/CompanionRuntime"
        rt.mkdir(parents=True)
        executable=source/"Contents/MacOS/Native"
        executable.parent.mkdir(parents=True)
        executable.write_bytes(b"NATIVE")
        (source/"Contents/Info.plist").write_bytes(plistlib.dumps({
            "CFBundleName":installer.previous.DISPLAY,
            "CFBundleDisplayName":installer.previous.DISPLAY,
            "CFBundleIdentifier":"io.bboy.fixture"+installer.previous.SUFFIX,
            "CFBundleExecutable":"Native"}))
        # Test the real original Project UI; not a simplified fake.
        (rt/installer.PROJECT_UI).write_text(
            (ROOT/"companion/bboy_projectui.py").read_text())
        (rt/installer.CRATE).write_text(
            '"""Complete CrateHome Companion 1.3.2"""')
        for item in ("bboy_projectsync.py","bboy_projectfile.py",
                     "bboy_fxproject_783.py","bboy_usb.py",
                     "bboy_beta132_quick_ui.py","bboy_beta132_quick_compare.py",
                     "bboy_beta130_restore_profile.py",
                     "bboy_beta131_portable_profile.py",
                     "beta126_drum_swap.py","beta110_dx7_swap.py",
                     "beta100_sample_swap.py","beta101_recovery.py",
                     "bboy_beta120_banks.py","bboy_companion.py"):
            (rt/item).write_bytes(("original "+item).encode())
        return source
    def test_inspect_and_verify_change_only_ui_and_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.fixture_app(tmp)
            dest=Path(tmp)/"New 1.3.3.app"
            src,dst,info,changed=installer.inspect(source,dest)
            self.assertEqual((src,dst),(source,dest))
            self.assertIn(installer.NEW_CALL,changed[installer.PROJECT_UI])
            self.assertIn("sync.send_to_device(",changed[installer.PROJECT_UI])
            self.assertIn("projects.save_file(",changed[installer.PROJECT_UI])
            self.assertEqual(changed[installer.PROJECT_UI].count(installer.NEW_CALL),1)
            self.assertIn("Companion 1.3.3",changed[installer.CRATE])
            # Simulate installer effect without calling macOS codesign.
            import shutil
            shutil.copytree(source,dest)
            target=installer.runtime(dest)
            for name,body in changed.items():
                (target/name).write_text(body)
            meta=dict(info)
            meta["CFBundleIdentifier"]+=installer.SUFFIX
            meta["CFBundleName"]=meta["CFBundleDisplayName"]=installer.DISPLAY
            (dest/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
            self.assertTrue(installer.verify(source,dest,info,changed))
            self.assertEqual(
                (installer.runtime(source)/"bboy_projectsync.py").read_bytes(),
                (target/"bboy_projectsync.py").read_bytes())
            (target/"bboy_projectsync.py").write_text("tampered uploader")
            with self.assertRaisesRegex(installer.Stop,"original.*module"):
                installer.verify(source,dest,info,changed)
    def test_inspector_rejects_unknown_project_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=self.fixture_app(tmp)
            ui=installer.runtime(source)/installer.PROJECT_UI
            ui.write_text(ui.read_text().replace(
                installer.OLD_CALL,"dangerous_upload()"))
            with self.assertRaisesRegex(installer.Stop,"not recognised"):
                installer.inspect(source,Path(tmp)/"New.app")

if __name__=="__main__":
    unittest.main()
