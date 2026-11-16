"""Offline full Companion 1.3.8 / FM818 identity and archive regression.

Synthesises actual installed 1.3.7 patch-chain source from exact older
repository modules where possible. No MIDI, USB or native app launch.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta154_fm818_complete_companion_v138 as b


def installed_137_fixture(name):
    """Reapply 1.3.5->1.3.6->1.3.7 scoped patches to original repo module.

    This is deliberately NOT substituted for the final --check, which
    audits the owner's ACTUAL installed complete signed 1.3.7 app.
    """
    content=(ROOT/"companion"/name).read_text(encoding="utf-8")
    if name in b.b149.ID_MODULES or name in b.b149.PRESENTATION_MODULES:
        if name in ("beta100_sample_swap.py","beta101_recovery.py",
                    "beta110_dx7_swap.py"):
            content=content.replace("FM-1_811","FM-1_816")
        if name=="bboy_beta128b_crate.py":
            content=content.replace("Companion 1.2.8B","Companion 1.3.4")
            content=content.replace("import bboy_beta128b_recovery as recovery",
                                    "import bboy_beta132_quick_ui as recovery")
        content=b.b149.patch_file(name,content)
    elif name in (b.b149.WORKFLOW,b.b149.BANK,b.b149.USB):
        content=b.b149.patch_file(name,content)
    if name in b.b150.FILES:
        # The original repo bank UI lacks a separately installed B124
        # batch hook; it is tested against the REAL installed runtime in
        # B154 --check rather than invented in this original source.
        if name=="bboy_projectui.py":
            raise unittest.SkipTest("project chain requires installed full 1.3.7")
        content=b.b150.patch_file(name,content)
    if name in b.prior.MODULES:
        content=(b.prior.patch_workflow(content) if name=="bboy_beta127_workflow.py"
                 else b.prior.patch_advanced_drum(content))
    return content


def fm818(name):
    return b.patch_file(name,installed_137_fixture(name))


class CompleteFM818(unittest.TestCase):
    def test_exact_uploaded_firmware_and_verified_owner_memory_metrics(self):
        self.assertEqual(b.FW_SHA,
          "88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039")
        self.assertEqual(b.NATIVE_SHA,
          "d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097")
        self.assertEqual(b.FW_BYTES,699956)
        self.assertEqual(b.NATIVE_BYTES,345920)
        self.assertEqual(b.BANK_SHA,
          "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")
        self.assertEqual(b.FW_DEFAULT.name,b.FW_NAME)
        self.assertIn("fwsc-"+b.FW_SHA,str(b.FW_DEFAULT))
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertNotEqual(b.SOURCE,b.DEST)

    def test_previous_working_complete_app_is_not_replaced(self):
        self.assertIn("1.3.8",b.DEST.name)
        self.assertEqual(b.SUFFIX,".fm818complete138")
        self.assertEqual(b.prior.DISPLAY,"B-Boy Companion Beta 1.3.7 FM817 Complete")
        src=(ROOT/"scripts/install_beta154_fm818_complete_companion_v138.py").read_text()
        self.assertIn("shutil.copytree(source,staged,symlinks=True)",src)
        self.assertIn("not dest.exists() and not dest.is_symlink()",src)
        self.assertIn("need(before==after,",src)
        self.assertIn("originalasset.read_bytes()==oldasset.read_bytes()",src)
        self.assertIn("prior.prior.audit_runtime(rt)",src)

    def test_owner_working_native_host_signing_route_is_resolvable(self):
        # B154 adds one installer generation beyond B151. Verify the
        # actual imported module chain resolves to callable codesign;
        # merely grepping a string cannot catch a missing .prior level.
        signer=(b.prior.prior.prior.prior.previous.previous.prior
                .previous.previous.prior.base.codesign)
        self.assertTrue(callable(signer))

    def test_expected_complete_live_transfer_modules_retained(self):
        self.assertEqual(set(b.LIVE),set(b.b149.ID_MODULES))
        self.assertIn("bboy_beta120_banks.py",b.PATCHED)
        self.assertIn("bboy_beta130_restore_profile.py",b.PATCHED)
        self.assertIn("bboy_beta143_fm816_ram_restore.py",b.PATCHED)
        self.assertIn("bboy_projectui.py",b.PATCHED)
        self.assertIn("bboy_beta131_portable_ui.py",b.PATCHED)
        self.assertIn("bboy_beta127_workflow.py",b.PATCHED)
        self.assertIn("bboy_beta126_drum_ui.py",b.PATCHED)
        self.assertIn("bboy_usb.py",b.PATCHED)
        self.assertEqual(len(b.PATCHED),len(set(b.PATCHED)))

    def test_profiles_keep_original_immutable_schema_and_two_history_markers(self):
        s=fm818("bboy_beta129_profiles.py")
        self.assertIn('SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"',s)
        self.assertIn('IDENTITY="FM-1_818"',s)
        self.assertIn('info.get("device_identity") in ("FM-1_816","FM-1_817",IDENTITY)',s)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816","FM-1_817",IDENTITY)',s)
        self.assertIn('"device_identity":IDENTITY',s)
        self.assertIn('data.get("firmware_identity")==IDENTITY',s)
        self.assertIn("def verify_snapshot(",s)
        self.assertIn("def verify_snapshot(",s)
        # Snapshot enumeration is owned by the FULL Backup UI, not the
        # profile reader module. Test that route on installed app audit.

    def test_real_patched_library_accepts_FM816_FM817_and_FM818_markers(self):
        src=fm818("bboy_beta129_profiles.py")
        module=types.ModuleType("_fm818_profile_reader_fixture")
        module.__file__=str(ROOT/"companion/bboy_beta129_profiles.py")
        exec(compile(src,module.__file__,"exec"),module.__dict__)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/"profiles").mkdir()
            marker=root/module.MARKER
            for identity in ("FM-1_816","FM-1_817","FM-1_818"):
                data=(json.dumps({"schema":module.LIBRARY_SCHEMA,
                                   "device_identity":identity,
                                   "profiles_directory":"profiles",
                                   "created_utc":"20261114T090000000000Z"})+"\n")
                marker.write_text(data)
                with self.subTest(identity=identity):
                    self.assertEqual(module.library(root),(root,True))
                    self.assertEqual(module.resolve_backup_selection(root),
                                     (root,True,None,False))
                    self.assertEqual(marker.read_text(),data)
            marker.write_text(marker.read_text().replace("FM-1_818","FM-1_815"))
            with self.assertRaises(module.Stop):
                module.library(root)

    def test_restore_profile_verifies_historical_metadata_but_live_FM818(self):
        s=fm818("bboy_beta130_restore_profile.py")
        self.assertIn('IDENTITY="FM-1_818"',s)
        self.assertIn('PHRASE="RESTORE VERIFIED FM818 PROFILE"',s)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816","FM-1_817",IDENTITY)',s)
        self.assertIn('captured["firmware_identity"]==IDENTITY',s)
        self.assertIn('"I ACCEPT FM818 APP FLASH RISK"',s)
        self.assertIn("profiles.save_snapshot(",s)
        self.assertIn("drum_sender(item,plan.port,",s)
        self.assertIn("current.discover_firmware(",s)

    def test_drum_planner_pins_actual_B153_fwsc_and_same_BBD1(self):
        s=fm818("bboy_beta126_drum_plan.py")
        self.assertIn('FWSC_SHA256="'+b.FW_SHA+'"',s)
        self.assertIn('IDENTITY="FM-1_818"',s)
        self.assertIn('KICK_BBD1_SHA256="'+b.BANK_SHA+'"',s)
        self.assertIn('fw.parse(raw,IDENTITY)',s)
        self.assertIn('receipt.get("firmware_identity")==IDENTITY',s)
        self.assertNotIn(b.prior.FW_SHA,s)

    def test_automatic_restore_and_drum_workflow_use_new_app_resource(self):
        s=fm818("bboy_beta127_workflow.py")
        self.assertIn("VERIFIED_FM818_FWSC=",s)
        self.assertIn("VERIFIED_FM818_SHA256="+repr(b.FW_SHA),s)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM818_FWSC,)",s)
        self.assertIn(repr(b.ASSET_DIR),s)
        self.assertIn(repr(b.FW_NAME),s)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,s)
        self.assertIn("plan.firmware_plain(path)",s)
        self.assertNotIn("VERIFIED_FM817_FWSC",s)
        self.assertNotIn(b.prior.FW_SHA,s)
        self.assertNotIn('REPO_ROOT/"hardware/ac791n/build/',s)

    def test_workflow_pins_both_asset_definition_and_discovery(self):
        old=installed_137_fixture("bboy_beta127_workflow.py")
        self.assertEqual(old.count("VERIFIED_FM817_FWSC"),2)
        updated=b.patch_file("bboy_beta127_workflow.py",old)
        self.assertEqual(updated.count("VERIFIED_FM818_FWSC"),2)
        self.assertNotIn("VERIFIED_FM817_FWSC",updated)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM818_FWSC,)",updated)
        with self.assertRaisesRegex(b.Stop,"definition/discovery drifted"):
            b.patch_file("bboy_beta127_workflow.py",
                         old.replace("FIRMWARE_CANDIDATES=(VERIFIED_FM817_FWSC,)",
                                     "FIRMWARE_CANDIDATES=(unknown_candidate,)"))

    def test_separate_receipts_and_normal_drum_full_confirmations(self):
        sender=fm818("beta126_drum_swap.py")
        ui=fm818("bboy_beta127_drum_ui.py")
        self.assertIn('IDENTITY="FM-1_818"',sender)
        self.assertIn('typed=="I ACCEPT FM818 APP FLASH RISK"',sender)
        self.assertIn('WRITER_CONSENT="I ACCEPT FM818 APP FLASH RISK"',ui)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,sender)
        self.assertIn("source_reads",sender)
        self.assertIn("readback_verified",sender)
        self.assertIn("return live.send(transition,port,WRITER_CONSENT,",ui)
        self.assertIn("workflow.prepare_wav(",ui)

    def test_advanced_drum_uses_new_bundled_firmware(self):
        s=fm818("bboy_beta126_drum_ui.py")
        self.assertIn('PHRASE="I ACCEPT FM818 APP FLASH RISK"',s)
        self.assertIn(repr(b.ASSET_DIR),s)
        self.assertIn(repr(b.FW_NAME),s)
        self.assertNotIn(b.prior.FW_NAME,s)
        self.assertIn("plan.firmware_plain(path)",s)
        self.assertIn("return live.send(current,port,typed,",s)

    def test_portable_uses_new_live_target_but_original_codec(self):
        s=fm818("bboy_beta131_portable_ui.py")
        self.assertIn('firmware_identity="FM-1_818"',s)
        self.assertIn('firmware_sha256=pinned.FWSC_SHA256',s)
        self.assertIn('transport_abi="BBOY-FM816-EXACT-PAD-0x05"',s)
        self.assertIn("portable.plan_portable_target(",s)
        self.assertIn("Current registered target: FM-1_818",s)

    def test_project_ram_writer_and_other_live_clients_retarget(self):
        for n in ("beta100_sample_swap.py","beta101_recovery.py",
                  "beta110_dx7_swap.py",
                  "bboy_beta130_fm816_sample_restore.py",
                  "bboy_beta130_fm816_dx7_restore.py",
                  "bboy_beta132_quick_compare.py",
                  "bboy_beta143_fm816_ram_restore.py"):
            with self.subTest(module=n):
                code=fm818(n)
                self.assertIn("FM-1_818",code)
                self.assertNotIn('IDENTITY="FM-1_817"',code)
                self.assertNotIn("IDENTITY='FM-1_817'",code)
        s=fm818("bboy_beta143_fm816_ram_restore.py")
        self.assertIn('SUPPORTED_WRITE_IDENTITY="FM-1_818"',s)
        self.assertIn("trusted_identity(",s)
        self.assertIn("sync.parse_bbp1(record)",s)
        self.assertIn("sync._upload(",s)

    def test_current_display_and_Bass_editor_verbiage(self):
        ui=fm818("bboy_beta123_bass_ui.py")
        self.assertIn("physical writes require FM818 and HOME+SELECT.",ui)
        self.assertIn("bass.prepare_patch(",ui)
        self.assertIn("wire.inspect_bank(",ui)
        restore=fm818("bboy_beta130_restore_ui.py")
        self.assertIn("restore.PHRASE",restore)
        self.assertIn("restore.execute(",restore)

    def test_serialised_CoreMIDI_worker_preserved(self):
        usb=fm818("bboy_usb.py")
        self.assertIn("_PORT_SCAN_LOCK=threading.Lock()",usb)
        self.assertIn("with _PORT_SCAN_LOCK:",usb)
        self.assertIn("def list_ports()->MidiPorts:",usb)

    def test_bad_firmware_is_rejected_before_any_device_use(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/b.FW_NAME
            p.write_bytes(b"NOT REAL FM818")
            with self.assertRaisesRegex(b.Stop,"length or SHA-256 mismatch"):
                b.verified_firmware(p)
            symlink=Path(folder)/"unsafe.fwsc"
            symlink.symlink_to(p)
            with self.assertRaisesRegex(b.Stop,"symlink"):
                b.verified_firmware(symlink)

    def test_no_old_drum_fwsc_or_copied_historical_backup_mutation(self):
        source=(ROOT/"scripts/install_beta154_fm818_complete_companion_v138.py").read_text()
        self.assertIn("len(asset.read_bytes())==FW_BYTES",source)
        self.assertIn("sha(asset.read_bytes())==FW_SHA",source)
        self.assertIn("source must be complete installed 1.3.7 FM817",source)
        self.assertIn("must be complete",source)
        self.assertIn("prior.prior.audit_runtime(rt)",source)
        self.assertIn("need(before==after,",source)
        self.assertIn("oldrt,newrt=runtime(source),runtime(dest)",source)
        self.assertIn("prior.resource_path(source)",source)
        self.assertIn("not asset.parent.is_symlink()",source)
        self.assertIn("ast.parse(src,filename=path.name)",source)

    def test_no_USB_MIDI_FWSC_flash_or_user_sound_writes_during_install(self):
        s=(ROOT/"scripts/install_beta154_fm818_complete_companion_v138.py").read_text()
        for marker in ("mido.open_input(","mido.open_output(",
                       "bboy_usb.probe_identity(","usb_write(","fl_erase(",
                       "ota_fwrite(","M-UPGRADE(","send_firmware("):
            self.assertNotIn(marker,s)
        self.assertIn("os.rename(staged,dest)",s)
        self.assertIn("prior.prior.prior.prior.previous.previous",s)
        self.assertIn("NO USB / NO MIDI / NO NOR",s)


if __name__=="__main__":
    unittest.main()
