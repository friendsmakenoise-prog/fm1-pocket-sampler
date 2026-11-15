"""B157: full FM819 Companion 1.3.9, actual existing app route parity tests.

Source-fixture tests preserve original archive schemas and verify *real*
historical library parsing. Owner Mac --check independently audits their
actual installed complete 1.3.8 application before any new installation.
No USB, MIDI, NOR, updater or physical FM-1 access during these tests.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),
              str(ROOT/"tests/beta124")]
import install_beta157_fm819_complete_companion_v139 as b
import test_beta154_fm818_complete_companion_v138 as old_tests


def installed_138_fixture(name):
    return b.prior.patch_file(name,old_tests.installed_137_fixture(name))


def fm819(name):
    return b.patch_file(name,installed_138_fixture(name))


class CompleteCompanionFM819(unittest.TestCase):
    def test_uploaded_b156_sha_and_checked_native_binary_pinned_exactly(self):
        self.assertEqual(b.FW_SHA,
          "cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3")
        self.assertEqual(b.NATIVE_SHA,
          "5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7")
        self.assertEqual(b.NATIVE_BYTES,346000)
        self.assertEqual(b.FW_BYTES,699956)
        self.assertEqual(b.BANK_SHA,b.prior.BANK_SHA)
        self.assertEqual(b.OLD_ID,"FM-1_818")
        self.assertEqual(b.NEW_ID,"FM-1_819")
        self.assertEqual(b.FW_NAME,
          "FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc")
        self.assertEqual(b.FW_DEFAULT.name,b.FW_NAME)
        self.assertIn("fwsc-"+b.FW_SHA,str(b.FW_DEFAULT))

    def test_app_is_separate_complete_not_partial_and_existing_138_retained(self):
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertNotEqual(b.SOURCE,b.DEST)
        self.assertIn("B-Boy Companion Beta 1.3.9 FM819 Complete.app",str(b.DEST))
        self.assertEqual(b.SUFFIX,".fm819complete139")
        self.assertEqual(b.DISPLAY,"B-Boy Companion Beta 1.3.9 FM819 Complete")
        self.assertEqual(b.prior.DISPLAY,
                         "B-Boy Companion Beta 1.3.8 FM818 Complete")
        script=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        self.assertIn("shutil.copytree(source,staged,symlinks=True)",script)
        self.assertIn("not dest.exists() and not dest.is_symlink()",script)
        self.assertIn("need(before==after,",script)
        self.assertIn("os.rename(staged,dest)",script)

    def test_native_host_signer_call_chain_resolves_all_generations(self):
        # This tests the callable, not merely a literal in source:
        # B157 has one further installer level than B154.
        fn=(b.prior.prior.prior.prior.prior.previous.previous.prior
            .previous.previous.prior.base.codesign)
        self.assertTrue(callable(fn))
        script=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        self.assertIn("prior.prior.prior.prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)",script)

    def test_all_existing_live_clients_and_original_full_modules_preserved(self):
        self.assertEqual(b.LIVE,b.prior.LIVE)
        self.assertEqual(b.PATCHED,b.prior.PATCHED)
        self.assertEqual(b.REQUIRED,b.prior.REQUIRED)
        for module in ("bboy_companion.py","bboy_beta120_banks.py",
                       "bboy_beta124_abc_batch_restore.py",
                       "bboy_beta129_profiles.py",
                       "bboy_beta130_restore_profile.py",
                       "bboy_beta126_drum_plan.py","bboy_beta127_workflow.py",
                       "bboy_beta131_portable_profile.py",
                       "bboy_beta131_portable_ui.py",
                       "bboy_beta143_fm816_ram_restore.py",
                       "bboy_projectui.py","bboy_projectsync.py",
                       "bboy_beta132_quick_ui.py","bboy_usb.py"):
            with self.subTest(module=module):
                self.assertIn(module,b.REQUIRED)

    def test_legacy_profile_schema_preserved_with_all_three_old_device_ids(self):
        s=fm819("bboy_beta129_profiles.py")
        self.assertIn('SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"',s)
        self.assertIn('IDENTITY="FM-1_819"',s)
        self.assertIn('info.get("device_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',s)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',s)
        self.assertIn('"device_identity":IDENTITY',s)
        self.assertIn('data.get("firmware_identity")==IDENTITY',s)
        self.assertIn("def verify_snapshot(",s)

    def test_real_unmodified_library_marker_files_816_817_818_819(self):
        # Execute actual production profile parser; prove offline marker
        # acceptance, reject unsupported version, never rewrite source.
        source=fm819("bboy_beta129_profiles.py")
        module=types.ModuleType("_fm819_real_profiles_reader")
        module.__file__=str(ROOT/"companion/bboy_beta129_profiles.py")
        exec(compile(source,module.__file__,"exec"),module.__dict__)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"profiles").mkdir()
            marker=root/module.MARKER
            for v in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819"):
                raw=json.dumps({
                    "schema":module.LIBRARY_SCHEMA,
                    "device_identity":v,
                    "profiles_directory":"profiles",
                    "created_utc":"20261115T120000000000Z"
                })+"\n"
                marker.write_text(raw)
                with self.subTest(v=v):
                    self.assertEqual(module.library(root),(root,True))
                    self.assertEqual(module.resolve_backup_selection(root),
                                     (root,True,None,False))
                    self.assertEqual(marker.read_text(),raw)
            marker.write_text(raw.replace("FM-1_819","FM-1_815"))
            with self.assertRaises(module.Stop):
                module.library(root)

    def test_restore_accepts_historical_profile_only_for_offline_metadata(self):
        src=fm819("bboy_beta130_restore_profile.py")
        self.assertIn('IDENTITY="FM-1_819"',src)
        self.assertIn('PHRASE="RESTORE VERIFIED FM819 PROFILE"',src)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818",IDENTITY)',src)
        self.assertIn('captured["firmware_identity"]==IDENTITY',src)
        self.assertIn('"I ACCEPT FM819 APP FLASH RISK"',src)
        self.assertIn("profiles.save_snapshot(",src)
        self.assertIn("drum_sender(item,plan.port,",src)
        self.assertIn("current.discover_firmware(",src)

    def test_planner_sha_identity_bbd1_and_physical_receipt_gates(self):
        src=fm819("bboy_beta126_drum_plan.py")
        self.assertIn('IDENTITY="FM-1_819"',src)
        self.assertIn('FWSC_SHA256="'+b.FW_SHA+'"',src)
        self.assertIn('KICK_BBD1_SHA256="'+b.BANK_SHA+'"',src)
        self.assertIn('fw.parse(raw,IDENTITY)',src)
        self.assertIn('receipt.get("firmware_identity")==IDENTITY',src)
        self.assertNotIn(b.prior.FW_SHA,src)

    def test_main_and_advanced_drum_UI_keep_consent_and_readback(self):
        for n in ("bboy_beta127_drum_ui.py","bboy_beta126_drum_ui.py",
                  "beta126_drum_swap.py"):
            with self.subTest(module=n):
                s=fm819(n)
                self.assertIn("I ACCEPT FM819 APP FLASH RISK",s)
                self.assertNotIn("I ACCEPT FM818 APP FLASH RISK",s)
        live=fm819("beta126_drum_swap.py")
        self.assertIn('IDENTITY="FM-1_819"',live)
        self.assertIn("readback_verified",live)
        self.assertIn("source_reads",live)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,live)
        regular=fm819("bboy_beta127_drum_ui.py")
        self.assertIn("workflow.prepare_wav(",regular)
        self.assertIn("return live.send(transition,port,WRITER_CONSENT,",regular)
        advanced=fm819("bboy_beta126_drum_ui.py")
        self.assertIn("return live.send(current,port,typed,",advanced)
        self.assertIn("plan.firmware_plain(path)",advanced)

    def test_workflow_bundles_right_firmware_and_two_sites_retagged(self):
        old=installed_138_fixture("bboy_beta127_workflow.py")
        self.assertEqual(old.count("VERIFIED_FM818_FWSC"),2)
        current=b.patch_file("bboy_beta127_workflow.py",old)
        self.assertEqual(current.count("VERIFIED_FM819_FWSC"),2)
        self.assertNotIn("VERIFIED_FM818_FWSC",current)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM819_FWSC,)",current)
        self.assertIn("VERIFIED_FM819_SHA256="+repr(b.FW_SHA),current)
        self.assertIn(repr(b.ASSET_DIR),current)
        self.assertIn(repr(b.FW_NAME),current)
        self.assertIn("plan.firmware_plain(path)",current)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,current)
        self.assertNotIn("REPO_ROOT/\"hardware/ac791n/build",current)
        with self.assertRaisesRegex(b.Stop,"definition/discovery drifted"):
            b.patch_file("bboy_beta127_workflow.py",
                old.replace("FIRMWARE_CANDIDATES=(VERIFIED_FM818_FWSC,)",
                            "FIRMWARE_CANDIDATES=(missing_asset,)"))

    def test_program_bank_abc_triple_dx7_and_midi_queues_are_inherited(self):
        # Original full installed UI tested again by --check on owner's Mac,
        # plus strict static assertions in audit_runtime. Don't invent a
        # synthetic full bank UI from an older repository fixture.
        s=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        for marker in ("def restore_abc_batch_archive(",
                       "BBOY_ABC_BATCH_RESTORE_V1",
                       "def send_dx7(","def send_sample(",
                       'self.events.put((\\"ports\\", ports))',
                       "_PORT_SCAN_LOCK=threading.Lock()"):
            self.assertIn(marker,s)
        usb=fm819("bboy_usb.py")
        self.assertIn("with _PORT_SCAN_LOCK:",usb)
        self.assertIn("def list_ports()->MidiPorts:",usb)

    def test_project_BBP1_RAM_writer_real_parser_and_gated_upload(self):
        ram=fm819("bboy_beta143_fm816_ram_restore.py")
        self.assertIn('SUPPORTED_WRITE_IDENTITY="FM-1_819"',ram)
        self.assertIn("trusted_identity(",ram)
        self.assertIn("sync.parse_bbp1(record)",ram)
        self.assertIn("sync._upload(",ram)
        ui=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        self.assertIn("fm816_ram_restore.send_to_device(",ui)
        self.assertIn("future_project_backup.get_from_device(",ui)
        self.assertIn('self.queue.put((\\"ports\\",ports))',ui)

    def test_portable_abi_codec_remains_historic_but_live_target_is_new(self):
        ui=fm819("bboy_beta131_portable_ui.py")
        self.assertIn('firmware_identity="FM-1_819"',ui)
        self.assertIn('firmware_sha256=pinned.FWSC_SHA256',ui)
        self.assertIn('transport_abi="BBOY-FM816-EXACT-PAD-0x05"',ui)
        self.assertIn("portable.plan_portable_target(",ui)
        self.assertIn("Current registered target: FM-1_819",ui)
        self.assertEqual(b.ARCHIVE_CODEC,"FM816-RAW-SAMPLE-ULAW-76800")
        self.assertEqual(b.ARCHIVE_SCHEMA,"BBOY-FM816-PROFILE-BACKUP-V1")

    def test_bass_and_full_restore_ui_continue_installed_flows(self):
        bass=fm819("bboy_beta123_bass_ui.py")
        self.assertIn("physical writes require FM819 and HOME+SELECT.",bass)
        self.assertIn("bass.prepare_patch(",bass)
        restore=fm819("bboy_beta130_restore_ui.py")
        self.assertIn("restore.PHRASE",restore)
        self.assertIn("restore.execute(",restore)

    def test_old_818_and_817_pinned_fwsc_retained_separately(self):
        s=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        for marker in ("originalasset.read_bytes()==oldasset.read_bytes()",
                       "oldercopy.read_bytes()==older.read_bytes()",
                       "sha(older.read_bytes())==prior.prior.FW_SHA",
                       "need(before==after,",
                       "asset.read_bytes()==firmware"):
            self.assertIn(marker,s)
        self.assertNotEqual(b.ASSET_DIR,b.prior.ASSET_DIR)
        self.assertNotEqual(b.ASSET_DIR,b.prior.prior.ASSET_DIR)

    def test_verify_rejects_fake_firmware_before_any_usb_access(self):
        with tempfile.TemporaryDirectory() as d:
            fake=Path(d)/b.FW_NAME
            fake.write_bytes(b"unsafe candidate")
            with self.assertRaisesRegex(b.Stop,"length or SHA-256 mismatch"):
                b.verified_firmware(fake)
            target=Path(d)/"symlink.fwsc"
            target.symlink_to(fake)
            with self.assertRaisesRegex(b.Stop,"symlink"):
                b.verified_firmware(target)

    def test_all_runtime_modules_AST_audited_and_installed_file_copy_gated(self):
        s=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        for mark in (
                "len(paths)>=40",
                "ast.parse(src,filename=path.name)",
                "old=prior.audit_runtime(rt)",
                "report=audit_runtime(rt,changes)",
                "return audit_runtime(newrt)",
                "need(before==after,",
                "not dest.exists() and not dest.is_symlink()",
                "asset.parent.mkdir(mode=0o755)",
                "sha(asset.read_bytes())==FW_SHA",
                "source must be complete installed 1.3.8"):
            self.assertIn(mark,s)

    def test_no_software_device_transport_or_firmware_flash_in_installer(self):
        s=(ROOT/"scripts/install_beta157_fm819_complete_companion_v139.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "bboy_usb.probe_identity(","ota_fwrite(",
                          "fl_erase(","usb_write(","M-UPGRADE(",
                          "send_firmware(","flash_device("):
            self.assertNotIn(forbidden,s)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH",s)


if __name__=="__main__":
    unittest.main()
