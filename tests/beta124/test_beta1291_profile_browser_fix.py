"""Beta1.2.9.1: old Mac Finder metadata bug + safe full-app clone tests.

No Tk root, no physical MIDI, no write, no NOR or firmware flash.
"""
from __future__ import annotations
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta1291_profile_browser_fix as fix
import bboy_beta129_backup_ui as browser

class ProfileBrowserPatch(unittest.TestCase):
    def test_safe_macos_finder_metadata_does_not_hide_real_snapshots(self):
        # Test using genuinely valid model snapshots via the existing
        # 2-snapshot regression in test_beta129_profiles; this test checks
        # the exact browser-metadata boundary independently as well.
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for file in (".DS_Store",".localized","._20261111T101930789934Z"):
                p=root/file
                p.write_bytes(b"finder")
                self.assertTrue(browser._is_macos_metadata(p))
            unexpected=root/"notes.txt"
            unexpected.write_bytes(b"not a saved backup")
            self.assertFalse(browser._is_macos_metadata(unexpected))
            link=root/"._link"
            link.symlink_to(unexpected)
            with self.assertRaisesRegex(Exception,"unsafe macOS metadata"):
                browser._is_macos_metadata(link)
            bad=root/".DS_Store"
            bad.write_bytes(b"x"*65537)
            with self.assertRaisesRegex(Exception,"unsafe macOS metadata"):
                browser._is_macos_metadata(bad)

class ProfileBrowserClone(unittest.TestCase):
    def setUp(self):
        self.work=tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        root=Path(self.work.name)
        self.source=root/"BBOY 1.2.9.app"
        self.dest=root/"BBOY 1.2.9.1.app"
        self.runtime=self.source/"Contents/Resources/CompanionRuntime"
        self.runtime.mkdir(parents=True)
        executable=self.source/"Contents/MacOS/B-Boy"
        executable.parent.mkdir()
        executable.write_bytes(b"original complete native launcher")
        info={
            "CFBundleIdentifier":"com.example.bboy"+fix.previous.SUFFIX,
            "CFBundleName":fix.previous.DISPLAY,
            "CFBundleDisplayName":fix.previous.DISPLAY,
            "CFBundleExecutable":"B-Boy"
        }
        (self.source/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        self.runtime.joinpath(fix.CRATE).write_text(
            "import bboy_beta129_backup_ui as recovery\n"
            "def init(root):\n"
            "    root.title('B-BOY // THE CRATE Companion 1.2.8B')\n")
        self.runtime.joinpath(fix.UI).write_text(
            "def list_snapshots(folder):\n"
            "    raise RuntimeError('unexpected profile snapshot entry')\n")
        for name in ("bboy_companion.py","bboy_beta129_profiles.py",
                     "bboy_beta128b_recovery.py","bboy_beta120_banks.py",
                     "beta126_drum_swap.py","beta100_sample_swap.py",
                     "beta101_recovery.py","beta110_dx7_swap.py",
                     "bboy_projectui.py",
                     "bboy_onecopy_wire.py"):
            (self.runtime/name).write_text("# original "+name+"\n")
        (self.runtime/"profile-restore-sentinel.bin").write_bytes(
            b"Original source files MUST NOT CHANGE.")
        self.bytes_before={
            f.name:f.read_bytes() for f in self.runtime.iterdir() if f.is_file()
        }

    def test_cloned_full_companion_fixes_only_browser_and_title(self):
        src,dst,meta,ui,crate=fix.inspect(self.source,self.dest)
        self.assertIn("def _is_macos_metadata(",ui)
        self.assertIn("1.2.9.1",crate)
        self.assertNotIn("unexpected profile snapshot entry",ui)
        with patch.object(fix.previous.base,"codesign",return_value=None):
            result=fix.install(src,dst,meta,ui,crate)
        self.assertEqual(result,dst)
        self.assertTrue(fix.verify(src,dst,meta,ui,crate))
        after_source={
            f.name:f.read_bytes() for f in self.runtime.iterdir() if f.is_file()
        }
        self.assertEqual(after_source,self.bytes_before)
        out=fix.runtime(dst)
        self.assertEqual((out/"profile-restore-sentinel.bin").read_bytes(),
                         self.bytes_before["profile-restore-sentinel.bin"])
        for name in ("beta126_drum_swap.py","beta100_sample_swap.py",
                     "beta110_dx7_swap.py","bboy_projectui.py",
                     "bboy_beta129_profiles.py"):
            self.assertEqual((out/name).read_bytes(),self.bytes_before[name])
        with self.assertRaisesRegex(fix.Stop,"already exists"):
            fix.install(src,dst,meta,ui,crate)

    def test_rejects_corrupted_transport_or_unknown_previous_app(self):
        src,dst,meta,ui,crate=fix.inspect(self.source,self.dest)
        with patch.object(fix.previous.base,"codesign",return_value=None):
            fix.install(src,dst,meta,ui,crate)
        (fix.runtime(dst)/"beta126_drum_swap.py").write_bytes(b"changed")
        with self.assertRaisesRegex(fix.Stop,"original working"):
            fix.verify(src,dst,meta,ui,crate)
        plist=self.source/"Contents/Info.plist"
        altered=dict(plistlib.loads(plist.read_bytes()))
        altered["CFBundleName"]="not the complete app"
        plist.write_bytes(plistlib.dumps(altered))
        with self.assertRaisesRegex(fix.Stop,"not the complete"):
            fix.inspect(self.source,self.dest.parent/"different.app")

if __name__=="__main__":
    unittest.main()
