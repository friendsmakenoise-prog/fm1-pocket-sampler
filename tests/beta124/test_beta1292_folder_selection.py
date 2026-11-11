"""B-BOY 1.2.9.2 populated-folder picker + complete app clone.

No Tk windows, no physical MIDI, and no firmware/NOR writing.
Real model snapshots and synthetic UI controls verify that selecting
the Main PROFILE directory works as well as selecting the library root.
"""
from __future__ import annotations
from datetime import datetime,timezone
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta129_profiles as profiles
import bboy_beta129_backup_ui as ui
import install_beta1292_flexible_backup_folder as installer
import test_beta129_profiles as fixtures

class Var:
    def __init__(self,value=""):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value

class Picker(dict):
    def __setitem__(self,name,value):
        return super().__setitem__(name,value)
    def __getitem__(self,name):
        return super().__getitem__(name)

class FolderChoice(fixtures.FM816Profiles):
    def panel(self):
        panel=ui.RecoveryPanel.__new__(ui.RecoveryPanel)
        panel.backup_busy=False
        panel.backup_root=Var("")
        panel.profile=Var("Main2")
        panel.profile_picker=Picker()
        panel.backup_status=Var("")
        return panel

    def test_choose_populated_main_profile_directly(self):
        saved=profiles.save_snapshot(self.root,"Main",self.data,
            now=datetime(2026,11,11,10,19,tzinfo=timezone.utc))
        profile=self.root/"profiles"/"Main"
        panel=self.panel()
        with patch.object(ui.filedialog,"askdirectory",return_value=str(profile)),\
             patch.object(ui.messagebox,"askyesno") as confirm,\
             patch.object(ui.messagebox,"showerror") as error:
            panel.choose_folder()
        confirm.assert_not_called();error.assert_not_called()
        self.assertEqual(panel.backup_root.get(),str(self.root))
        self.assertEqual(panel.profile.get(),"Main")
        self.assertEqual(panel.profile_picker["values"],["Main"])
        self.assertIn("Existing backups ready",panel.backup_status.get())
        self.assertTrue(profiles.verify_snapshot(saved)["full_four_bank_archive_ready"])

    def test_choose_populated_normal_folder_requires_confirmation(self):
        root=self.root/"Your Samples"
        root.mkdir()
        userfile=root/"clap.wav"
        userfile.write_bytes(b"precious user sample")
        proposed=root/profiles.LIBRARY_SUBFOLDER
        panel=self.panel()
        with patch.object(ui.filedialog,"askdirectory",return_value=str(root)),\
             patch.object(ui.messagebox,"askyesno",return_value=False) as prompt,\
             patch.object(ui.messagebox,"showerror") as error:
            panel.choose_folder()
        prompt.assert_called_once()
        error.assert_not_called()
        self.assertFalse(proposed.exists())
        self.assertEqual(userfile.read_bytes(),b"precious user sample")
        self.assertEqual(panel.backup_root.get(),"")

        with patch.object(ui.filedialog,"askdirectory",return_value=str(root)),\
             patch.object(ui.messagebox,"askyesno",return_value=True) as prompt,\
             patch.object(ui.messagebox,"showerror") as error:
            panel.choose_folder()
        prompt.assert_called_once();error.assert_not_called()
        self.assertTrue(proposed.is_dir())
        self.assertEqual(panel.backup_root.get(),str(proposed))
        self.assertEqual(panel.profile.get(),"Main")
        self.assertEqual(userfile.read_bytes(),b"precious user sample")

    def test_open_nonempty_library_with_unrelated_files(self):
        first=profiles.save_snapshot(self.root,"Main",self.data)
        (self.root/"desktop-notes.txt").write_text("do not remove")
        panel=self.panel()
        with patch.object(ui.filedialog,"askdirectory",return_value=str(self.root)),\
             patch.object(ui.messagebox,"askyesno") as prompt,\
             patch.object(ui.messagebox,"showerror") as error:
            panel.choose_folder()
        prompt.assert_not_called();error.assert_not_called()
        self.assertEqual(panel.backup_root.get(),str(self.root))
        self.assertEqual(panel.profile.get(),"Main")
        self.assertTrue(profiles.verify_snapshot(first)["full_four_bank_archive_ready"])
        self.assertEqual((self.root/"desktop-notes.txt").read_text(),"do not remove")

class CompleteCompanionClone(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path=Path(self.tmp.name)
        self.source=path/"B-Boy Complete 1.2.9.app"
        self.dest=path/"B-Boy Complete 1.2.9.2.app"
        runtime=self.source/"Contents/Resources/CompanionRuntime"
        runtime.mkdir(parents=True)
        executable=self.source/"Contents/MacOS"/"B-Boy"
        executable.parent.mkdir()
        executable.write_bytes(b"working full native companion")
        info={
            "CFBundleIdentifier":"com.example.bboy"+installer.prior.SUFFIX,
            "CFBundleName":installer.prior.DISPLAY,
            "CFBundleDisplayName":installer.prior.DISPLAY,
            "CFBundleExecutable":"B-Boy"}
        (self.source/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        (runtime/installer.CRATE).write_text(
            "import bboy_beta129_backup_ui as recovery\n"
            "def display(root):\n"
            "    root.title('B-BOY Companion 1.2.8B')\n")
        (runtime/installer.UI).write_text(
            "def list_snapshots(root,profile):\n"
            "    raise RuntimeError('unexpected profile snapshot entry')\n")
        (runtime/installer.MODEL).write_text(
            "def library(root):return root,False\n"
            "def save_snapshot(*args):return None\n")
        for name in installer.ESSENTIAL:
            file=runtime/name
            if not file.exists():file.write_text("# preserved "+name+"\n")
        (runtime/"BBOY_Project_Editor_Keep.bin").write_bytes(b"Do not alter projects")
        self.rt=runtime
        self.before={x.name:x.read_bytes() for x in runtime.iterdir()}

    def test_clones_complete_app_only_ui_model_and_title(self):
        src,dst,meta,patches=installer.inspect(self.source,self.dest)
        self.assertEqual(set(patches),set(installer.PATCHED))
        self.assertIn("resolve_backup_selection(",patches[installer.MODEL])
        self.assertIn("messagebox.askyesno(",patches[installer.UI])
        self.assertIn("1.2.9.2",patches[installer.CRATE])
        with patch.object(installer.prior.base,"codesign",return_value=None):
            installer.install(src,dst,meta,patches)
        self.assertTrue(installer.verify(src,dst,meta,patches))
        self.assertEqual({x.name:x.read_bytes() for x in self.rt.iterdir()},self.before)
        for name in installer.ESSENTIAL:
            self.assertEqual((installer.runtime(dst)/name).read_bytes(),self.before[name])
        with self.assertRaisesRegex(installer.Stop,"already exists"):
            installer.install(src,dst,meta,patches)

    def test_refuses_mutated_original_writer_or_wrong_installed_app(self):
        src,dst,meta,patches=installer.inspect(self.source,self.dest)
        with patch.object(installer.prior.base,"codesign",return_value=None):
            installer.install(src,dst,meta,patches)
        (installer.runtime(dst)/"beta126_drum_swap.py").write_bytes(b"CHANGED")
        with self.assertRaisesRegex(installer.Stop,"original FM816"):
            installer.verify(src,dst,meta,patches)
        meta_file=self.source/"Contents/Info.plist"
        bad=dict(plistlib.loads(meta_file.read_bytes()),CFBundleName="unknown")
        meta_file.write_bytes(plistlib.dumps(bad))
        with self.assertRaisesRegex(installer.Stop,"not the expected"):
            installer.inspect(self.source,self.dest.parent/"another.app")

if __name__=="__main__":
    unittest.main()
