"""B-BOY 1.3.2 Quick Compare host regression, all source clients unchanged.

No USB hardware or actual NOR writes. Simulates real 32-byte legacy
A/B/C & DX7 full slot READ and only TWO 4KiB physical encrypted drum
metadata sectors. On-device RESTORE continues to call previous double-
read client; fast fingerprint cannot authorize writing.
"""
from __future__ import annotations
from pathlib import Path
import plistlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch,Mock

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import bboy_beta132_quick_compare as quick
import bboy_beta132_quick_ui as ui
import bboy_beta131_portable_ui as previous_ui
import bboy_beta130_restore_profile as old_restore
import bboy_beta129_profiles as profiles
import bboy_beta126_drum_wire as wire
import bboy_beta124_drum_bank as drums
import stageaz_fwsc as fw
import test_beta129_profiles as existing_fixture
import install_beta132_quick_compare_companion as installer

class Input:
    def __enter__(self):return self
    def __exit__(self,*a):return False
class Midi:
    def open_input(self,n):return Input()
    def open_output(self,n):return Input()
class Usb:
    def list_ports(self):
        return types.SimpleNamespace(inputs=("Felucca",),outputs=("Felucca",))
    def probe_identity(self,*a,**k):return "FM-1_816"
    def _mido(self):return Midi()

class QuickMetadataTests(existing_fixture.FM816Profiles):
    def _mocked(self,*,live=None,headers=None):
        if live is None:live=self.data
        if headers is None:headers=self.raw
        seen={"samples":[],"dx":0,"sectors":[],"ops":[]}
        def read_sample(rx,tx,mido,codec,slot):
            seen["samples"].append(slot);return live["samples"][slot]
        def read_dx(rx,tx,mido,codec):
            seen["dx"]+=1;return live["dx7_bass"]
        def exchange(rx,tx,mido,op,nonce):
            seen["ops"].append(op)
            if op!=wire.CAPS:raise AssertionError("forbidden write opcode")
            return wire.OK,b""
        def sector(rx,tx,mido,idx,nonce):
            seen["sectors"].append(idx)
            if idx not in (0,1):raise AssertionError("full audio sector read in QUICK preview")
            return headers[idx*4096:(idx+1)*4096]
        return seen,read_sample,read_dx,exchange,sector

    def test_quick_unchanged_source_reads_one_pass_only_and_does_not_write(self):
        original=profiles.save_snapshot(self.root,"Main",self.data)
        previous={p.name:p.read_bytes() for p in original.iterdir() if p.is_file()}
        seen,abc,dx,exchange,sector=self._mocked()
        with patch.object(quick.profiles,"usb",Usb()),\
             patch.object(quick.profiles.abc,"_read",side_effect=abc),\
             patch.object(quick.profiles.dx7,"_read_bank",side_effect=dx),\
             patch.object(quick.profiles.drum,"_exchange",side_effect=exchange),\
             patch.object(quick.profiles.drum,"_read_sector",side_effect=sector):
            output=quick.quick_compare_connected(original,"Felucca")
        self.assertFalse(output.has_changes)
        self.assertFalse(output.physically_double_read_verified)
        self.assertEqual(output.physical_writes,0)
        self.assertEqual(seen["samples"],list("ABC"))
        self.assertEqual(seen["dx"],1)
        self.assertEqual(seen["sectors"],[0,1])
        self.assertEqual(seen["ops"],[wire.CAPS])
        self.assertEqual(quick.ONE_PASS_READ_FRAMES,7712)
        self.assertEqual(quick.FULL_DOUBLE_READ_FRAMES,29248)
        self.assertGreater(quick.FULL_DOUBLE_READ_FRAMES/quick.ONE_PASS_READ_FRAMES,3.7)
        self.assertEqual({p.name:p.read_bytes() for p in original.iterdir() if p.is_file()},
                         previous)

    def test_detects_changed_samples_and_physical_pad_without_full_drum_read(self):
        original=profiles.save_snapshot(self.root,"Main",self.data)
        kit=self.fx.fx.kit.replace_key(2,b"\x93"*1050,"NEW SNARE")
        update=wire.build_transition(self.fx.plain,kit,2)
        modified=bytearray(self.fx.plain)
        modified[wire.BASE:wire.END]=update.new_bank
        updated_encrypted=fw.encrypt_flash(bytes(modified))[wire.BASE:wire.END]
        live={"samples":dict(self.data["samples"],A=b"\x77"*76800),
              "dx7_bass":b"\x44"*8192}
        seen,abc,dx,exchange,sector=self._mocked(live=live,headers=updated_encrypted)
        with patch.object(quick.profiles,"usb",Usb()),\
             patch.object(quick.profiles.abc,"_read",side_effect=abc),\
             patch.object(quick.profiles.dx7,"_read_bank",side_effect=dx),\
             patch.object(quick.profiles.drum,"_exchange",side_effect=exchange),\
             patch.object(quick.profiles.drum,"_read_sector",side_effect=sector):
            diff=quick.quick_compare_connected(original,"Felucca")
        self.assertEqual(diff.changed_samples,("A",))
        self.assertTrue(diff.changed_dx7)
        self.assertEqual(diff.changed_drums,(2,))
        self.assertFalse(diff.physically_double_read_verified)
        self.assertIn("full double-read",diff.summary())
        self.assertEqual(seen["sectors"],[0,1])

    def test_invalid_or_mixed_bbd1_headers_refused(self):
        original=profiles.save_snapshot(self.root,"Main",self.data)
        changed=bytearray(self.raw)
        changed[30]^=1
        seen,abc,dx,exchange,sector=self._mocked(headers=bytes(changed))
        with patch.object(quick.profiles,"usb",Usb()),\
             patch.object(quick.profiles.abc,"_read",side_effect=abc),\
             patch.object(quick.profiles.dx7,"_read_bank",side_effect=dx),\
             patch.object(quick.profiles.drum,"_exchange",side_effect=exchange),\
             patch.object(quick.profiles.drum,"_read_sector",side_effect=sector):
            with self.assertRaisesRegex(quick.Stop,"header|metadata|CRC32"):
                quick.quick_compare_connected(original,"Felucca")
        self.assertEqual(seen["sectors"],[0,1])
        self.assertFalse((self.root/"profiles"/"Before Restore").exists())

    def test_rejects_wrong_identity_or_damaged_source_before_usb_read(self):
        original=profiles.save_snapshot(self.root,"Main",self.data)
        file=original/"A.ulaw"
        file.write_bytes(b"corrupt")
        fake_usb=Usb()
        with patch.object(fake_usb,"probe_identity",wraps=fake_usb.probe_identity) as probe,\
             patch.object(quick.profiles,"usb",fake_usb):
            with self.assertRaises(Exception):
                quick.quick_compare_connected(original,"Felucca")
            probe.assert_not_called()
        file.write_bytes(self.data["samples"]["A"])
        class Wrong(Usb):
            def probe_identity(self,*a,**k):return "FM-1_814"
        with patch.object(quick.profiles,"usb",Wrong()):
            with self.assertRaisesRegex(quick.Stop,"FM-1_816"):
                quick.quick_compare_connected(original,"Felucca")

    def test_quick_ui_inherits_full_double_read_physical_restore_unchanged(self):
        self.assertTrue(issubclass(ui.RecoveryPanel,previous_ui.RecoveryPanel))
        self.assertNotIn("restore_profile",ui.RecoveryPanel.__dict__)
        self.assertNotIn("_run_physical",ui.RecoveryPanel.__dict__)
        self.assertIn("check_profile",ui.RecoveryPanel.__dict__)
        self.assertTrue(hasattr(old_restore,"preview_connected"))
        old_ui=(ROOT/"companion/bboy_beta130_restore_ui.py").read_text()
        self.assertIn("plan=restore.preview_connected(folder,port",old_ui)
        self.assertIn("restore.execute(",old_ui)
        source=(ROOT/"companion/bboy_beta132_quick_compare.py").read_text()
        for forbidden in ("wire.SELECT", "wire.DATA", "wire.BEGIN",
                          "wire.VERIFY", "wire.SEAL", "drum_writer.send(",
                          "sample_sender(", "firmware_flash("):
            self.assertNotIn(forbidden,source)

class AppClone(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        self.source=root/"Complete 131.app"
        self.destination=root/"Complete 132.app"
        rt=self.source/"Contents/Resources/CompanionRuntime"
        rt.mkdir(parents=True)
        exe=self.source/"Contents/MacOS/B-Boy"
        exe.parent.mkdir()
        exe.write_bytes(b"native full Companion")
        meta={
            "CFBundleIdentifier":"com.bboy.full"+installer.prior.SUFFIX,
            "CFBundleName":installer.prior.DISPLAY,
            "CFBundleDisplayName":installer.prior.DISPLAY,
            "CFBundleExecutable":"B-Boy"}
        (self.source/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
        (rt/installer.CRATE).write_text(
            "import bboy_beta131_portable_ui as recovery\n"
            "def title(root):root.title('Companion 1.3.1')\n")
        for name in set(installer.REQUIRED)|set(installer.prior.REQUIRED)|{"beta101_recovery.py"}:
            if not (rt/name).exists():
                (rt/name).write_bytes(("# preserved "+name).encode())
        (rt/"sentinel.py").write_text("# all original sources remain identical")
        self.rt=rt
        self.baseline={p.name:p.read_bytes() for p in rt.iterdir() if p.is_file()}

    def test_complete_app_preserved_and_separate_install_verified(self):
        src,dst,meta,crate,extras=installer.inspect(self.source,self.destination)
        self.assertEqual(set(extras),set(installer.MODULES))
        self.assertIn("Companion 1.3.2",crate)
        with patch.object(installer.prior.previous.previous.prior.base,"codesign",
                          return_value=None):
            installer.install(src,dst,meta,crate,extras)
        self.assertTrue(installer.verify(src,dst,meta,crate,extras))
        self.assertEqual({p.name:p.read_bytes() for p in self.rt.iterdir() if p.is_file()},
                         self.baseline)
        out=installer.runtime(dst)
        for name in installer.REQUIRED:
            self.assertEqual((out/name).read_bytes(),self.baseline[name])
        with self.assertRaisesRegex(installer.Stop,"already exists"):
            installer.install(src,dst,meta,crate,extras)

    def test_reject_mutation_of_original_physical_client(self):
        src,dst,meta,crate,extras=installer.inspect(self.source,self.destination)
        with patch.object(installer.prior.previous.previous.prior.base,"codesign",
                          return_value=None):
            installer.install(src,dst,meta,crate,extras)
        (installer.runtime(dst)/"beta126_drum_swap.py").write_bytes(b"TAMPERED")
        with self.assertRaisesRegex(installer.Stop,"original backup"):
            installer.verify(src,dst,meta,crate,extras)

if __name__=="__main__":
    unittest.main()
