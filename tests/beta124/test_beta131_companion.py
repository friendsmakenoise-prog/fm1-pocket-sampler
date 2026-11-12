"""B-BOY 1.3.1 separate portable-profile full Companion clone.

Host-only. Proves new cross-firmware content export/verification
is layered on the existing full Restore Profile UI without changing
any FM816 physical transfer, project or legacy source file.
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
import install_beta131_portable_profiles_companion as installer
import bboy_beta131_portable_ui as ui
import bboy_beta131_portable_profile as portable
import bboy_beta130_restore_ui as old

class PortableCompanion(unittest.TestCase):
    def test_ui_inherits_full_original_backup_restore_and_has_no_new_writer(self):
        self.assertTrue(issubclass(ui.RecoveryPanel,old.RecoveryPanel))
        text=(ROOT/"companion/bboy_beta131_portable_ui.py").read_text()
        for expected in ("portable.export(", "portable.verify(",
                         "Export selected profile", "Verify a portable profile"):
            self.assertIn(expected,text)
        for forbidden in ("mido.open_output(", "drum_writer.send(",
                          "sample816.send(", "M-UPGRADE --flash"):
            self.assertNotIn(forbidden,text)
        model=(ROOT/"companion/bboy_beta131_portable_profile.py").read_text()
        self.assertNotIn("mido.open_output(",model)
        self.assertNotIn("flash_write(",model)
        self.assertNotIn("M-UPGRADE --flash",model)

    def test_complete_separate_app_preserves_all_old_sender_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary)
            source=base/"BBOY Complete 1.3.0.app"
            dest=base/"BBOY Complete 1.3.1.app"
            rt=source/"Contents/Resources/CompanionRuntime"
            rt.mkdir(parents=True)
            launch=source/"Contents/MacOS/B-Boy"
            launch.parent.mkdir(parents=True)
            launch.write_bytes(b"full original native launcher")
            meta={
                "CFBundleIdentifier":"com.example.bboy"+installer.previous.SUFFIX,
                "CFBundleName":installer.previous.DISPLAY,
                "CFBundleDisplayName":installer.previous.DISPLAY,
                "CFBundleExecutable":"B-Boy"}
            (source/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
            (rt/installer.CRATE).write_text(
                "import bboy_beta130_restore_ui as recovery\n"
                "def title(root):root.title('Companion 1.3.0')\n")
            for name in set(installer.REQUIRED)|set(installer.previous.PARENTS):
                p=rt/name
                if p.exists():continue
                p.write_bytes(("# exact old client "+name+"\n").encode())
            (rt/"user_projects.bin").write_bytes(b"original project data")
            original={p.name:p.read_bytes() for p in rt.iterdir()}
            a,b,info,changed,modules=installer.inspect(source,dest)
            self.assertEqual(set(modules),set(installer.MODULES))
            self.assertIn(installer.NEW,changed)
            with patch.object(installer.previous.previous.prior.base,
                              "codesign",return_value=None):
                installer.install(a,b,info,changed,modules)
            self.assertTrue(installer.verify(a,b,info,changed,modules))
            self.assertEqual(original,{p.name:p.read_bytes() for p in rt.iterdir()})
            new=installer.runtime(dest)
            for name in installer.REQUIRED:
                self.assertEqual((new/name).read_bytes(),original[name])
            for name,text in modules.items():
                self.assertEqual((new/name).read_text(),text)
            with self.assertRaisesRegex(installer.Stop,"already exists"):
                installer.install(a,b,info,changed,modules)

    def test_refuses_corrupted_original_client_in_new_clone(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary)
            source=base/"BBOY Complete 1.3.0.app"
            dest=base/"BBOY Complete 1.3.1.app"
            rt=source/"Contents/Resources/CompanionRuntime"
            rt.mkdir(parents=True)
            launch=source/"Contents/MacOS/B-Boy"
            launch.parent.mkdir(parents=True)
            launch.write_bytes(b"complete launcher")
            meta={
                "CFBundleIdentifier":"com.example.bboy"+installer.previous.SUFFIX,
                "CFBundleName":installer.previous.DISPLAY,
                "CFBundleDisplayName":installer.previous.DISPLAY,
                "CFBundleExecutable":"B-Boy"}
            (source/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
            (rt/installer.CRATE).write_text(
                "import bboy_beta130_restore_ui as recovery\n"
                "def title(root):root.title('Companion 1.3.0')\n")
            for name in set(installer.REQUIRED)|set(installer.previous.PARENTS):
                (rt/name).write_text("# original\n")
            src,dst,meta,crate,bundles=installer.inspect(source,dest)
            with patch.object(installer.previous.previous.prior.base,
                              "codesign",return_value=None):
                installer.install(src,dst,meta,crate,bundles)
            (installer.runtime(dst)/"beta126_drum_swap.py").write_bytes(b"TAMPERED")
            with self.assertRaisesRegex(installer.Stop,"old FM816 sound"):
                installer.verify(src,dst,meta,crate,bundles)

if __name__=="__main__":
    unittest.main()
