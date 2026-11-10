"""Beta128A Dusty Crate full-Companion clone and theme invariants.

No Tk mainloop or device is opened in CI. Test exact preservation of
every previous full app Python module while the new home route changes,
plus accessible original Crate/legacy module and FM816 tab handlers.
"""
from __future__ import annotations
import ast
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta128a_dusty_crate_companion as new
import install_beta120_companion as base
import bboy_beta128_theme as theme
import bboy_beta128_crate as crate

class DustyCrateDesign(unittest.TestCase):
    def test_shared_small_screen_palette_is_simple_and_original(self):
        self.assertEqual(theme.PALETTE["accent"],theme.ORANGE)
        self.assertEqual(theme.text_contrast_pair(),(theme.INK,theme.PAPER))
        self.assertTrue(theme.HARDWARE_TOKENS["no_required_gradients"])
        self.assertIn("vinyl-ring",theme.HARDWARE_TOKENS["portable_motifs"])
        self.assertIn("crate-label",theme.HARDWARE_TOKENS["portable_motifs"])
        self.assertLessEqual(len(theme.PALETTE),15)
        self.assertTrue(all(isinstance(v,str) and len(v)==7 and v[0]=="#"
                            for v in theme.PALETTE.values()))

    def test_six_daily_tasks_and_advanced_legacy_workflow(self):
        self.assertEqual(len(crate.CARDS),6)
        self.assertEqual({a[5] for a in crate.CARDS},
                         {"samples","drums","synth","projects","record","device"})
        self.assertEqual(crate.ROUTES["drums"],("Bank Transfer","Drum Samples"))
        self.assertEqual(crate.ROUTES["synth"],("Bank Transfer","DX7 bank"))
        self.assertEqual(crate.ROUTES["abc-send"],
                         ("Bank Transfer","Sample A / B / C"))
        code=(ROOT/"companion/bboy_beta128_crate.py").read_text()
        self.assertIn("legacy.CrateHome(",code)
        self.assertIn("def attach_ports(",code)
        self.assertIn("def open_legacy(",code)
        self.assertIn("self.book.select(self._legacy.frame)",code)
        self.assertIn("self.book.select(selected)",code)
        # Version-specific old USB rehearsal functions are not in the
        # default new CrateHome body, but in the retained legacy module.
        for stale in ("FM-1_803/804 · USB RECEIPT",
                      "LIVE RECEIPT TEST","REHEARSE SAMPLE A"):
            self.assertNotIn(stale,code)
        # No new package-level send, erase, restore or file changes.
        for dangerous in ("mido.open_output(","fl_wren(",
                          "M-UPGRADE --flash","source_reads=0"):
            self.assertNotIn(dangerous,code)

class DustyCrateClone(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.source=self.root/"BBOY 1.2.7.app"
        self.dest=self.root/"BBOY 1.2.8A.app"
        rt=self.source/"Contents/Resources/CompanionRuntime"
        rt.mkdir(parents=True)
        exe=self.source/"Contents/MacOS"/"B-Boy"
        exe.parent.mkdir()
        exe.write_bytes(b"full native launcher")
        metadata={
           "CFBundleIdentifier":"com.bboy."+new.previous.SUFFIX,
           "CFBundleName":new.previous.DISPLAY,
           "CFBundleDisplayName":new.previous.DISPLAY,
           "CFBundleExecutable":"B-Boy"}
        with (self.source/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(metadata,f)
        main=(
            "from bboy_crate import CrateHome\n"
            "# BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER\n"
            "def build(self,root):\n"
            "    self.crate=CrateHome(self.tabs,root,{},None,None,None)\n"
            "    self.tabs.insert(0,self.crate.frame,text=' THE CRATE ')\n"
            "    self.bank_transfer=BankTransferTab(self.tabs, root, self)\n"
        )
        (rt/new.MAIN).write_text(main)
        for name in set(new.ESSENTIAL)|set(base.APP_REQUIRED):
            if name==new.MAIN:continue
            (rt/name).write_bytes(("# untouched "+name+"\n").encode())
        self.metadata=metadata
        self.rt=rt
        self.original={f.name:f.read_bytes() for f in rt.iterdir() if f.is_file()}

    def test_clone_keeps_every_original_source_and_legacy_and_current_ui(self):
        src,dst,meta,patched,mods=new.inspect(self.source,self.dest)
        self.assertIn(new.NEW,patched)
        self.assertNotIn(new.OLD,patched)
        self.assertIn("BankTransferTab(self.tabs, root, self)",patched)
        self.assertEqual(set(mods),set(new.MODULES))
        for name,blob in mods.items():
            ast.parse(blob.decode("utf-8"),filename=name)
        with patch.object(new.previous.full,"codesign",return_value=None):
            self.assertEqual(new.install(src,dst,meta,patched,mods),dst)
        self.assertTrue(new.verify(src,dst,meta,patched,mods))
        self.assertEqual({f.name:f.read_bytes() for f in self.rt.iterdir()
                          if f.is_file()},self.original)
        out=new.runtime(self.dest)
        for name in new.ESSENTIAL:
            self.assertEqual((out/name).read_bytes(),self.original[name])
        for name,blob in mods.items():
            self.assertEqual((out/name).read_bytes(),blob)
        with self.assertRaisesRegex(new.Stop,"already exists"):
            new.install(src,dst,meta,patched,mods)

    def test_rejects_modified_existing_transfer_and_wrong_source(self):
        src,dst,meta,patched,mods=new.inspect(self.source,self.dest)
        with patch.object(new.previous.full,"codesign",return_value=None):
            new.install(src,dst,meta,patched,mods)
        client=new.runtime(dst)/"beta126_drum_swap.py"
        client.write_text("STOP: unexpected change")
        with self.assertRaisesRegex(new.Stop,"original transfer"):
            new.verify(src,dst,meta,patched,mods)
        (self.source/"Contents/Info.plist").write_bytes(
            plistlib.dumps(dict(self.metadata,CFBundleName="UNKNOWN")))
        with self.assertRaisesRegex(new.Stop,"source is not"):
            new.inspect(self.source,self.root/"another.app")

if __name__=="__main__":
    unittest.main()
