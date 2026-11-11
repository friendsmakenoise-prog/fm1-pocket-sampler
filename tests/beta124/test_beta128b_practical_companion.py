"""Beta1.2.8B practical Companion: all handlers retained, fewer tabs.

Host synthetic tests only. No Tk window, no USB, no NOR and no FWSC
flash. The Recovery hub delegates EXACTLY to the original guarded
BankTransferTab methods and validates the common A/B/C + DX7 archive.
"""
from __future__ import annotations
import ast
from pathlib import Path
import plistlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta128b_practical_companion as installer
import bboy_beta128b_crate as crate
import bboy_beta128b_recovery as recovery

class Frame:
    def __init__(self,name):self.name=name
    def __repr__(self):return self.name

class FakeBook:
    def __init__(self,widgets):
        self.order=list(widgets)
        self.visible=set(widgets)
        self.labels={w:w.name for w in widgets}
        self.active=None
    def tabs(self):return [str(i) for i in range(len(self.order))]
    def nametowidget(self,entry):return self.order[int(entry)]
    def hide(self,widget):self.visible.discard(widget)
    def add(self,widget,text=None):
        if widget not in self.order:self.order.append(widget)
        self.visible.add(widget)
        if text:self.labels[widget]=text
    def tab(self,widget,option=None,**kwargs):
        if "text" in kwargs:self.labels[widget]=kwargs["text"]
        if option=="text":return self.labels[widget]
    def select(self,widget):self.active=widget

class ShortLabels(unittest.TestCase):
    def test_no_slogans_or_old_lab_captions_in_primary_ui(self):
        code=(ROOT/"companion/bboy_beta128b_crate.py").read_text()
        for phrase in ("DIG / CHOP / FLIP / REPEAT",
                       "Your beats. Your sound. Pick a side",
                       "ORIGINAL SOUNDS, NEW TRICKS",
                       "HOT-SWAP LAB","FM-1_803 / 804 · USB RECEIPT"):
            self.assertNotIn(phrase,code)
        self.assertEqual(len(crate.TASKS),6)
        self.assertEqual({task[0] for task in crate.TASKS},{
            "SAMPLES A/B/C","DRUMS","DX7 + BASS","PROJECTS","RECORD","RESTORE SOUNDS"})
        self.assertIn("companion=self", (ROOT/"scripts/install_beta128b_practical_companion.py").read_text())

    def test_compact_tabs_do_not_delete_original_widgets(self):
        home=Frame("THE CRATE")
        sample=Frame("A/B/C Samp")
        drums=Frame("16-Drum Kit")
        record=Frame("Record Input")
        storage=Frame("Sample Storage")
        device=Frame("USB Connection")
        projects=Frame("Projects")
        build=Frame("Build & Install")
        bank=Frame("Bank Transfer")
        book=FakeBook([home,sample,drums,record,storage,device,projects,build,bank])
        c=crate.CrateHome.__new__(crate.CrateHome)
        c.frame=home;c.book=book
        c.tabs={"sample":sample,"drums":drums,"record":record,
                "projects":projects,"device":device}
        c.companion=types.SimpleNamespace(
            bank_transfer=types.SimpleNamespace(frame=bank))
        c.status=types.SimpleNamespace(set=lambda x:None)
        c._compact_tabs()
        self.assertEqual(book.visible,{home,sample,projects,bank})
        self.assertEqual(len(book.order),9) # never destroys old top tabs
        self.assertEqual(book.active,home)

    def test_recovery_page_routes_without_device_commands(self):
        widget=Frame("restore")
        sample=Frame("Sample")
        projects=Frame("Projects")
        bank=Frame("Bank")
        book=FakeBook([sample,projects,bank])
        tabs={"sample":sample,"projects":projects}
        parent=types.SimpleNamespace(bank_transfer=types.SimpleNamespace(frame=bank))
        self.assertEqual(crate._route(book,tabs,parent,"restore",widget),
                         (widget,None,"Restore Sounds"))
        self.assertEqual(crate._route(book,tabs,parent,"samples",widget),
                         (sample,None,"Samples A/B/C"))

class RecoveryGuard(unittest.TestCase):
    def test_archive_checks_both_shared_bank_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            old={"backup_firmware":"FM-1_816","all_source_hashes_verified":True,
                 "dx7_bass_preserved":True,"snapshot":str(folder)}
            bank=folder/"dx7_bass_bank.bin"
            with patch.object(recovery.archives,"verify_archive",return_value=old) as a,\
                 patch.object(recovery.dx7,"inspect_file",return_value={"bytes":8192}) as b:
                info,target=recovery.check_archive(folder)
                self.assertEqual(target,bank)
                self.assertEqual(info,old)
                a.assert_called_once();b.assert_called_once_with(bank)
            bad=dict(old,dx7_bass_preserved=False)
            with patch.object(recovery.archives,"verify_archive",return_value=bad),\
                 patch.object(recovery.dx7,"inspect_file",return_value={}):
                with self.assertRaisesRegex(recovery.Stop,"no intact"):
                    recovery.check_archive(folder)

    def test_hub_delegates_to_old_guarded_restore_methods(self):
        events=[]
        class Var:
            def __init__(self,s=""):self.value=s
            def get(self):return self.value
            def set(self,val):self.value=val
        bank=types.SimpleNamespace(
            running=False,
            abc_batch_folder=Var(),
            dx7_path=Var(),
            dx7_status=Var(),
            restore_abc_batch_archive=lambda:events.append("ABC guarded"),
            send_dx7=lambda:events.append("DX7 guarded"))
        panel=recovery.RecoveryPanel.__new__(recovery.RecoveryPanel)
        panel.companion=types.SimpleNamespace(bank_transfer=bank)
        panel.folder=Var("/verified")
        panel.navigate=lambda s:events.append(s)
        record={"snapshot":"/verified","backup_firmware":"FM-1_816",
                "all_source_hashes_verified":True,"dx7_bass_preserved":True}
        with patch.object(recovery,"check_archive",return_value=(record,Path("/verified/dx7_bass_bank.bin"))):
            panel.restore_abc()
            panel.restore_dx7()
        self.assertEqual(events,["abc-send","ABC guarded","synth","DX7 guarded"])
        self.assertEqual(bank.abc_batch_folder.get(),"/verified")
        self.assertEqual(bank.dx7_path.get(),"/verified/dx7_bass_bank.bin")
        sender=(ROOT/"companion/bboy_beta128b_recovery.py").read_text()
        for forbidden in ("mido.open_output(","wire.BEGIN","fl_wren(",
                          "flash_write(","M-UPGRADE --flash"):
            self.assertNotIn(forbidden,sender)

class FullClone(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.src=self.root/"Complete 1.2.8A.app"
        self.dst=self.root/"Complete 1.2.8B.app"
        self.rt=self.src/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        exe=self.src/"Contents/MacOS"/"B-Boy"
        exe.parent.mkdir()
        exe.write_bytes(b"native full companion")
        plist={
           "CFBundleIdentifier":"com.bboy.test"+installer.previous.SUFFIX,
           "CFBundleName":installer.previous.DISPLAY,
           "CFBundleDisplayName":installer.previous.DISPLAY,
           "CFBundleExecutable":"B-Boy"}
        with (self.src/"Contents/Info.plist").open("wb") as f:plistlib.dump(plist,f)
        main=(
         "from bboy_beta128_crate import CrateHome\n"
         "# BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER\n"
         "def build(self,root):\n"
         "    self.crate=CrateHome(self.tabs,root,{\n"
         "        'sample':self.sample_frame,'projects':self.projects.frame,\n"
         "    },self.destination,self.slot,self.status)\n"
         "    self.bank_transfer = BankTransferTab(self.tabs, root, self)\n")
        (self.rt/installer.MAIN).write_text(main)
        for name in installer.REQUIRED:
            (self.rt/name).write_bytes(("# original "+name+"\n").encode())
        self.baseline={f.name:f.read_bytes() for f in self.rt.iterdir()}

    def test_install_distinct_app_all_old_sources_exact(self):
        src,dst,meta,patched,bundles=installer.inspect(self.src,self.dst)
        self.assertIn(installer.NEW,patched)
        self.assertIn(installer.NEW_CALL,patched)
        self.assertNotIn(installer.OLD,patched)
        self.assertEqual(set(bundles),set(installer.MODULES))
        for name,data in bundles.items():ast.parse(data.decode())
        with patch.object(installer.previous.previous.full,"codesign",return_value=None):
            installer.install(src,dst,meta,patched,bundles)
        self.assertTrue(installer.verify(src,dst,meta,patched,bundles))
        self.assertEqual({f.name:f.read_bytes() for f in self.rt.iterdir()},
                         self.baseline)
        with self.assertRaisesRegex(installer.Stop,"already exists"):
            installer.install(src,dst,meta,patched,bundles)

    def test_reject_altered_old_client_and_bad_parent(self):
        src,dst,meta,patched,bundles=installer.inspect(self.src,self.dst)
        with patch.object(installer.previous.previous.full,"codesign",return_value=None):
            installer.install(src,dst,meta,patched,bundles)
        client=installer.runtime(dst)/"beta126_drum_swap.py"
        client.write_bytes(b"damaged")
        with self.assertRaisesRegex(installer.Stop,"old sampler/drum"):
            installer.verify(src,dst,meta,patched,bundles)
        src_info=self.src/"Contents/Info.plist"
        plist=plistlib.loads(src_info.read_bytes())
        plist["CFBundleName"]="wrong"
        src_info.write_bytes(plistlib.dumps(plist))
        with self.assertRaisesRegex(installer.Stop,"not complete"):
            installer.inspect(self.src,self.root/"another.app")

if __name__=="__main__":
    unittest.main()
