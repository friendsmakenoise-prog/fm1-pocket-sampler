"""FM816 first-use physical sound backups: host-only safety and profile QA.

Tests exact encrypted drum NOR -> BBD1/16-voice kit, blank folder
initialization, named profiles, independent snapshot verifier, omitted
empty sound banks, read-only USB API calls and unmodified app clones.
No hardware is contacted in CI.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import plistlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta129_profiles as profiles
import bboy_beta129_backup_ui as ui
import install_beta129_profiles_companion as installer
import bboy_beta124_drum_bank as kit
import bboy_beta126_drum_wire as wire
import bboy_beta126_drum_plan as planner
import stageaz_fwsc as fw
import test_beta126_fm816_writer as fixture

class FM816Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM816WriterParity.setUpClass()
        cls.fx=fixture.FM816WriterParity
        cls.plain_bank=cls.fx.plain[wire.BASE:wire.END]
        cls.raw=fw.encrypt_flash(cls.fx.plain)[wire.BASE:wire.END]
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.fake_dx7=bytes([64])*8192
        self.data={"firmware_identity":"FM-1_816",
                   "samples":{"A":b"\x11"*76800,"B":b"\x22"*76800,
                              "C":b"\x33"*76800},
                   "dx7_bass":self.fake_dx7,
                   "drum_raw":self.raw,"drums":self.plain_bank}
        self.codec=patch.object(profiles.bass,"inspect_bank",
                  return_value={"dx7_voices":50,"bass_voices":10})
        self.codec.start()
        self.addCleanup(self.codec.stop)

    def test_raw_physical_readback_reconstructs_every_drum_without_fwsc(self):
        self.assertEqual(profiles.decrypt_drum_raw(self.raw),self.plain_bank)
        self.assertEqual(len(profiles.validate_snapshot(self.data).samples),16)
        altered=bytearray(self.raw)
        altered[10000]^=1
        with self.assertRaisesRegex(profiles.Stop,"CRC|drum"):
            profiles.decrypt_drum_raw(bytes(altered))
        self.assertEqual(len(self.raw),56*4096)

    def test_empty_folder_creates_verified_full_backup_and_second_profile(self):
        self.assertEqual(profiles.library(self.root),(self.root,False))
        start=datetime(2026,11,11,12,0,0,tzinfo=timezone.utc)
        first=profiles.save_snapshot(self.root,"Main",self.data,now=start)
        self.assertEqual(first,self.root/"profiles"/"Main"/"snapshots"/"20261111T120000000000Z")
        self.assertTrue((self.root/profiles.MARKER).exists())
        report=profiles.verify_snapshot(first)
        self.assertTrue(report["full_four_bank_archive_ready"])
        self.assertEqual(report["profile"],"Main")
        self.assertEqual(len(report["files"]),7)
        self.assertEqual(len(profiles.four.verify_archive(first)["slots"]),3)
        self.assertEqual(ui.list_named_profiles(self.root),["Main"])
        self.assertEqual(len(ui.list_snapshots(self.root,"Main")),1)
        with self.assertRaisesRegex(profiles.Stop,"already exists"):
            profiles.save_snapshot(self.root,"Main",self.data,now=start)
        second=profiles.save_snapshot(self.root,"Main",self.data,
                    now=start+timedelta(minutes=1))
        third=profiles.save_snapshot(self.root,"Different User",self.data,
                    now=start+timedelta(minutes=2))
        self.assertTrue(second.is_dir() and third.is_dir())
        self.assertEqual(ui.list_named_profiles(self.root),["Different User","Main"])
        self.assertEqual(len(ui.list_snapshots(self.root,"Main")),2)

    def test_picking_main_profile_or_existing_snapshot_resolves_backup_root(self):
        timestamp=datetime(2026,11,11,10,19,30,tzinfo=timezone.utc)
        snap=profiles.save_snapshot(self.root,"Main",self.data,now=timestamp)
        root=self.root
        self.assertEqual(profiles.resolve_backup_selection(root),
                         (root,True,None,False))
        self.assertEqual(
            profiles.resolve_backup_selection(root/"profiles"/"Main"),
            (root,True,"Main",False))
        self.assertEqual(
            profiles.resolve_backup_selection(root/"profiles"/"Main"/"snapshots"),
            (root,True,"Main",False))
        self.assertEqual(
            profiles.resolve_backup_selection(snap),
            (root,True,"Main",False))
        self.assertTrue(profiles.verify_snapshot(snap)["full_four_bank_archive_ready"])

    def test_nonempty_folder_preserves_user_files_in_dedicated_child(self):
        ordinary=self.root/"Existing Samples"
        ordinary.mkdir()
        (ordinary/"demo.wav").write_bytes(b"my existing sounds")
        (ordinary/"music.txt").write_text("keep me")
        proposed=ordinary/profiles.LIBRARY_SUBFOLDER
        self.assertEqual(profiles.resolve_backup_selection(ordinary),
                         (proposed,False,None,True))
        self.assertFalse(proposed.exists())  # preflight must never write
        proposed.mkdir()
        self.assertEqual(profiles.resolve_backup_selection(ordinary),
                         (proposed,False,None,False))
        saved=profiles.save_snapshot(proposed,"Main",self.data)
        self.assertTrue(profiles.verify_snapshot(saved)["full_four_bank_archive_ready"])
        self.assertEqual(profiles.resolve_backup_selection(ordinary),
                         (proposed,True,None,False))
        self.assertEqual((ordinary/"demo.wav").read_bytes(),b"my existing sounds")
        self.assertEqual((ordinary/"music.txt").read_text(),"keep me")

    def test_existing_bboy_library_with_other_files_still_opens(self):
        saved=profiles.save_snapshot(self.root,"Main",self.data)
        extra=self.root/"Cover Art.png"
        extra.write_bytes(b"original cover art")
        self.assertEqual(profiles.resolve_backup_selection(self.root),
                         (self.root,True,None,False))
        self.assertEqual(profiles.library(self.root),(self.root,True))
        self.assertEqual(len(ui.list_snapshots(self.root,"Main")),1)
        self.assertEqual(extra.read_bytes(),b"original cover art")
        self.assertEqual(profiles.verify_snapshot(saved)["profile"],"Main")

    def test_corrupt_library_marker_or_linked_profile_remains_refused(self):
        folder=self.root/"Sound Files"
        folder.mkdir()
        (folder/"user-project.wav").write_bytes(b"unrelated")
        (folder/profiles.MARKER).write_text('{"schema":"wrong"}')
        with self.assertRaises(profiles.Stop):
            profiles.resolve_backup_selection(folder)
        self.assertFalse((folder/profiles.LIBRARY_SUBFOLDER).exists())
        (folder/profiles.MARKER).unlink()
        profile=folder/profiles.LIBRARY_SUBFOLDER
        profile.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(profiles.Stop):
            profiles.resolve_backup_selection(folder)
        self.assertEqual((folder/"user-project.wav").read_bytes(),b"unrelated")

    def test_finder_metadata_does_not_make_blank_folder_unusable(self):
        (self.root/".DS_Store").write_bytes(b"finder metadata")
        self.assertEqual(profiles.library(self.root),(self.root,False))
        saved=profiles.save_snapshot(self.root,"Main",self.data)
        self.assertTrue(profiles.verify_snapshot(saved)["full_four_bank_archive_ready"])
        self.assertEqual((self.root/".DS_Store").read_bytes(),b"finder metadata")

    def test_two_main_backups_still_visible_with_finder_metadata(self):
        start=datetime(2026,11,11,10,19,30,tzinfo=timezone.utc)
        first=profiles.save_snapshot(self.root,"Main",self.data,now=start)
        second=profiles.save_snapshot(self.root,"Main",self.data,
            now=start+timedelta(minutes=8))
        snap_dir=self.root/"profiles"/"Main"/"snapshots"
        (snap_dir/".DS_Store").write_bytes(b"finder view")
        (snap_dir/".localized").write_bytes(b"")
        (snap_dir/"._20261111T101930000000Z").write_bytes(b"appledouble metadata")
        # One broken listing entry must not erase or hide either real backup.
        viewed=ui.list_snapshots(self.root,"Main")
        self.assertEqual([x[0] for x in viewed],[second,first])
        self.assertTrue(all(row["full_four_bank_archive_ready"] for _,row in viewed))
        self.assertEqual((snap_dir/".DS_Store").read_bytes(),b"finder view")
        self.assertTrue(first.is_dir() and second.is_dir())
        # An arbitrary file, link, or dangerous metadata is NOT ignored.
        (snap_dir/"unknown.txt").write_bytes(b"not a backup")
        with self.assertRaisesRegex(profiles.Stop,"unknown.txt"):
            ui.list_snapshots(self.root,"Main")
        (snap_dir/"unknown.txt").unlink()
        (snap_dir/"real-link").symlink_to(first,target_is_directory=True)
        with self.assertRaisesRegex(profiles.Stop,"real-link"):
            ui.list_snapshots(self.root,"Main")
        (snap_dir/"real-link").unlink()
        (snap_dir/".DS_Store").write_bytes(b"x"*65537)
        with self.assertRaisesRegex(profiles.Stop,"unsafe macOS metadata"):
            ui.list_snapshots(self.root,"Main")

    def test_empty_sample_slots_recorded_without_false_restore_eligibility(self):
        data=dict(self.data,samples=dict(self.data["samples"],B=None),
                  dx7_bass=None)
        dest=profiles.save_snapshot(self.root,"Main",data)
        report=profiles.verify_snapshot(dest)
        self.assertFalse(report["full_four_bank_archive_ready"])
        self.assertEqual(set(report["missing_banks"]),{"B.ulaw","dx7_bass_bank.bin"})
        self.assertFalse((dest/"manifest.json").exists())
        self.assertEqual(len(report["files"]),5)

    def test_refuses_nonempty_arbitrary_folder_and_path_traversal(self):
        (self.root/"example.wav").write_bytes(b"existing user data")
        with self.assertRaisesRegex(profiles.Stop,"not empty"):
            profiles.library(self.root)
        self.assertEqual((self.root/"example.wav").read_bytes(),b"existing user data")
        for bad in ("../outside","/tmp","A/B","..","", "bad\nx"):
            with self.assertRaises(profiles.Stop):
                profiles.profile_name(bad)
        (self.root/"example.wav").unlink()
        with self.assertRaisesRegex(profiles.Stop,"wrong actual"):
            profiles.save_snapshot(self.root,"Main",dict(self.data,firmware_identity="FM-1_999"))
        self.assertEqual(list(self.root.iterdir()),[])

    def test_tampered_local_files_refused_and_no_unverified_restore(self):
        path=profiles.save_snapshot(self.root,"Main",self.data)
        sample=path/"A.ulaw"
        raw=sample.read_bytes()
        sample.write_bytes(bytes([raw[0]^1])+raw[1:])
        with self.assertRaisesRegex(profiles.Stop,"damaged"):
            profiles.verify_snapshot(path)
        sample.write_bytes(raw)
        another=path/"drums_raw_encrypted.bin"
        original=another.read_bytes()
        another.write_bytes(original[:-1]+b"\0")
        with self.assertRaises(profiles.Stop):
            profiles.verify_snapshot(path)
        another.write_bytes(original)
        self.assertTrue(profiles.verify_snapshot(path)["full_four_bank_archive_ready"])

    def test_usb_live_capture_uses_read_only_ops_and_rejects_wrong_identity(self):
        class Endpoint:
            def __enter__(self):return self
            def __exit__(self,*a):return False
        class Midi:
            def open_input(self,name):return Endpoint()
            def open_output(self,name):return Endpoint()
        class Usb:
            def list_ports(self):return types.SimpleNamespace(
                inputs=("Felucca",),outputs=("Felucca",))
            def probe_identity(self,*a,**kw):return "FM-1_816"
            def _mido(self):return Midi()
        pairs=[]
        ops=[]
        idxs=[]
        def read_abc(rx,tx,mido,codec,slot):
            pairs.append(slot)
            return self.data["samples"][slot]
        def read_dx7(rx,tx,mido,codec):
            ops.append("DX7 READ")
            return self.fake_dx7
        def exchange(rx,tx,mido,op,nonce,**kw):
            ops.append(op)
            if op!=wire.CAPS:raise AssertionError("write operation attempted")
            return wire.OK,b""
        def sector(rx,tx,mido,index,nonce):
            idxs.append(index)
            return self.raw[index*4096:(index+1)*4096]
        with patch.object(profiles,"usb",Usb()),\
             patch.object(profiles.abc,"_read",side_effect=read_abc),\
             patch.object(profiles.dx7,"_read_bank",side_effect=read_dx7),\
             patch.object(profiles.drum,"_exchange",side_effect=exchange),\
             patch.object(profiles.drum,"_read_sector",side_effect=sector):
            got=profiles.read_connected("Felucca")
        self.assertEqual(got,self.data)
        self.assertEqual(pairs,list("AABBCC"))
        self.assertEqual(ops,["DX7 READ","DX7 READ",wire.CAPS])
        self.assertEqual(idxs,[i for i in range(56) for _ in (0,1)])
        class Old(Usb):
            def probe_identity(self,*a,**kw):return "FM-1_812"
        with patch.object(profiles,"usb",Old()):
            with self.assertRaisesRegex(profiles.Stop,"readback protocols"):
                profiles.read_connected("Felucca")

class FullProfileClone(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.src=self.base/"Complete 128B.app"
        self.dst=self.base/"Complete 129.app"
        self.rt=self.src/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        exe=self.src/"Contents/MacOS"/"B-Boy"
        exe.parent.mkdir()
        exe.write_bytes(b"native")
        meta={"CFBundleIdentifier":"com.example.bboy"+installer.previous.SUFFIX,
              "CFBundleName":installer.previous.DISPLAY,
              "CFBundleDisplayName":installer.previous.DISPLAY,
              "CFBundleExecutable":"B-Boy"}
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
        main=("from bboy_beta128b_crate import CrateHome\n"
              "# BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER\n")
        (self.rt/"bboy_companion.py").write_text(main)
        crate=("import bboy_beta128b_recovery as recovery\n"
               "def make(self,book,companion):\n"
               "    self.recovery=recovery.RecoveryPanel(book,companion,self.navigate)\n")
        (self.rt/installer.CRATE).write_text(crate)
        for name in installer.REQUIRED:
            if not (self.rt/name).exists():
                (self.rt/name).write_text("# old full app retained\n")
        # full.runtime requires the exact original transport files.
        for name in ("beta101_recovery.py",):
            if not (self.rt/name).exists(): (self.rt/name).write_text("# legacy\n")
        self.before={x.name:x.read_bytes() for x in self.rt.iterdir()}

    def test_install_and_verify_does_not_change_any_old_client(self):
        src,dst,meta,patched,bundles=installer.inspect(self.src,self.dst)
        with patch.object(installer.base,"codesign",return_value=None):
            installer.install(src,dst,meta,patched,bundles)
        self.assertTrue(installer.verify(src,dst,meta,patched,bundles))
        self.assertEqual({x.name:x.read_bytes() for x in self.rt.iterdir()},self.before)
        target=installer.runtime(dst)
        self.assertIn(installer.NEW,(target/installer.CRATE).read_text())
        for name,data in bundles.items():
            self.assertEqual((target/name).read_bytes(),data)
        with self.assertRaisesRegex(installer.Stop,"already exists"):
            installer.install(src,dst,meta,patched,bundles)

    def test_refuses_corrupted_old_runtime(self):
        src,dst,meta,patched,bundles=installer.inspect(self.src,self.dst)
        with patch.object(installer.base,"codesign",return_value=None):
            installer.install(src,dst,meta,patched,bundles)
        (installer.runtime(dst)/"beta126_drum_swap.py").write_bytes(b"bad")
        with self.assertRaisesRegex(installer.Stop,"original full Companion"):
            installer.verify(src,dst,meta,patched,bundles)

if __name__=="__main__":
    unittest.main()
