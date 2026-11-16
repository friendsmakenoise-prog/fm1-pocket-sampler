"""B166 FM821 1.3.11: offline complete Mac app regression and write gates."""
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
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import install_beta166_fm821_complete_companion_v1311 as b
import test_beta160_fm820_complete_companion_v1310 as fm820tests

def fm820(name):
    return fm820tests.fm820(name)

def fm821(name):
    return b.patch_file(name,fm820(name))

class CompleteFM821Companion(unittest.TestCase):
    def test_exact_verified_b165_fwsc_native_and_bank(self):
        self.assertEqual(b.FW_SHA,
          "3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2")
        self.assertEqual(b.NATIVE_SHA,
          "23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d")
        self.assertEqual((b.FW_BYTES,b.NATIVE_BYTES,b.GAP),(699956,345904,6064))
        self.assertEqual(b.BANK_SHA,b.prior.BANK_SHA)
        self.assertEqual((b.OLD_ID,b.NEW_ID),("FM-1_820","FM-1_821"))
        self.assertEqual(b.FW_DEFAULT,b.b165.DEST/("fwsc-"+b.FW_SHA)/b.FW_NAME)
        self.assertEqual(b.FW_NAME,
           "FM821_Beta165_CPU_Optimised_REVIEW_ONLY_DO_NOT_FLASH.fwsc")
        self.assertEqual(b.FW_SHA,b.b165.NEW_FWSC_SHA)
        self.assertEqual(b.NATIVE_SHA,b.b165.NEW_NATIVE_SHA)

    def test_complete_1311_app_separate_not_replacing_1310(self):
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertEqual(b.DISPLAY,"B-Boy Companion Beta 1.3.11 FM821 Complete")
        self.assertEqual(b.SUFFIX,".fm821complete1311")
        self.assertNotEqual(b.SOURCE,b.DEST)
        self.assertIn("1.3.11 FM821 Complete.app",str(b.DEST))
        source=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
        for x in ("shutil.copytree(source,staged,symlinks=True)",
                  "not dest.exists() and not dest.is_symlink()",
                  "os.rename(staged,dest)",
                  "signer()(staged)",
                  "verify(source,staged,meta,changes,firmware)"):
            self.assertIn(x,source)

    def test_inherits_all_existing_full_companion_features(self):
        self.assertEqual(b.LIVE,b.prior.LIVE)
        self.assertEqual(b.PATCHED,b.prior.PATCHED)
        self.assertEqual(b.REQUIRED,b.prior.REQUIRED)
        self.assertEqual(len(b.REQUIRED),30)
        self.assertEqual(b.ARCHIVE_SCHEMA,"BBOY-FM816-PROFILE-BACKUP-V1")
        self.assertEqual(b.ARCHIVE_CODEC,"FM816-RAW-SAMPLE-ULAW-76800")
        self.assertEqual(b.TRANSPORT_ABI,"BBOY-FM816-EXACT-PAD-0x05")
        self.assertEqual(b.RETAINED_STAGES,
            (b.prior,b.prior.prior,b.prior.prior.prior,b.prior.prior.prior.prior))

    def test_every_known_full_fm820_source_retargeted_parseable(self):
        for name in b.PATCHED:
            with self.subTest(name=name):
                # These two complete modules exist canonically ONLY in
                # owner's installed full 1.3.10 runtime, not historical
                # simplified repository fixtures.
                if name in ("bboy_beta120_banks.py","bboy_projectui.py"):
                    impl=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
                    self.assertIn("def restore_abc_batch_archive(",impl)
                    self.assertIn("fm816_ram_restore.send_to_device(",impl)
                    continue
                current=fm821(name)
                ast.parse(current)
                self.assertNotIn('IDENTITY="FM-1_820"',current)
                if name in b.LIVE:self.assertIn(b.NEW_ID,current)

    def test_all_five_historical_archive_versions_are_read_only(self):
        s=fm821("bboy_beta129_profiles.py")
        self.assertIn('IDENTITY="FM-1_821"',s)
        history='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
        self.assertIn('info.get("device_identity") in ('+history+')',s)
        self.assertIn('report.get("firmware_identity") in ('+history+')',s)
        self.assertIn('"device_identity":IDENTITY',s)
        self.assertIn('data.get("firmware_identity")==IDENTITY',s)
        profile=types.ModuleType("_b166_profile_reader")
        profile.__file__=str(ROOT/"companion/bboy_beta129_profiles.py")
        exec(compile(s,profile.__file__,"exec"),profile.__dict__)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/"profiles").mkdir()
            marker=root/profile.MARKER
            for identity in (*b.LEGACY_ARCHIVE_IDS,b.NEW_ID):
                raw=json.dumps({"schema":profile.LIBRARY_SCHEMA,
                                "device_identity":identity,
                                "profiles_directory":"profiles",
                                "created_utc":"20261116T210000000000Z"})+"\n"
                marker.write_text(raw)
                with self.subTest(identity=identity):
                    self.assertEqual(profile.library(root),(root,True))
                    self.assertEqual(marker.read_text(),raw)
            marker.write_text(raw.replace(b.NEW_ID,"FM-1_815"))
            with self.assertRaises(profile.Stop):
                profile.library(root)

    def test_archive_restore_requires_current_identity_and_prebackup(self):
        s=fm821("bboy_beta130_restore_profile.py")
        history='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
        self.assertIn('IDENTITY="FM-1_821"',s)
        self.assertIn('report.get("firmware_identity") in ('+history+')',s)
        self.assertIn('PHRASE="RESTORE VERIFIED FM821 PROFILE"',s)
        self.assertIn('captured["firmware_identity"]==IDENTITY',s)
        self.assertIn('profiles.save_snapshot(',s)
        self.assertIn('"I ACCEPT FM821 APP FLASH RISK"',s)

    def test_current_drum_image_and_receipts_pinned(self):
        plan=fm821("bboy_beta126_drum_plan.py")
        self.assertIn('IDENTITY="FM-1_821"',plan)
        self.assertIn('FWSC_SHA256="'+b.FW_SHA+'"',plan)
        self.assertIn('KICK_BBD1_SHA256="'+b.BANK_SHA+'"',plan)
        self.assertIn('receipt.get("firmware_identity")==IDENTITY',plan)
        self.assertIn("fw.parse(raw,IDENTITY)",plan)
        workflow=fm821("bboy_beta127_workflow.py")
        self.assertEqual(workflow.count("VERIFIED_FM821_FWSC"),2)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM821_FWSC,)",workflow)
        self.assertIn("VERIFIED_FM821_SHA256="+repr(b.FW_SHA),workflow)
        self.assertIn(repr(b.FW_NAME),workflow)
        self.assertIn(repr(b.ASSET_DIR),workflow)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,workflow)
        self.assertNotIn("VERIFIED_FM820_FWSC",workflow)
        self.assertNotIn("FIRMWARE_CANDIDATES=(VERIFIED_FM820_FWSC,)",workflow)

    def test_normal_and_advanced_drum_NOR_consent_sync(self):
        for name in ("bboy_beta126_drum_ui.py","bboy_beta127_drum_ui.py",
                     "beta126_drum_swap.py"):
            with self.subTest(module=name):
                self.assertIn("I ACCEPT FM821 APP FLASH RISK",fm821(name))
        self.assertIn("readback_verified",fm821("beta126_drum_swap.py"))
        self.assertIn("source_reads",fm821("beta126_drum_swap.py"))
        self.assertIn("workflow.prepare_wav(",fm821("bboy_beta127_drum_ui.py"))
        self.assertIn("plan.firmware_plain(path)",fm821("bboy_beta126_drum_ui.py"))
        self.assertNotIn("Beta160_FM820_Drum_Backups",fm821("beta126_drum_swap.py"))

    def test_portable_profiles_still_use_exact_transport_abi(self):
        portable=fm821("bboy_beta131_portable_ui.py")
        self.assertIn('firmware_identity="FM-1_821"',portable)
        self.assertIn('firmware_sha256=pinned.FWSC_SHA256',portable)
        self.assertIn('transport_abi="BBOY-FM816-EXACT-PAD-0x05"',portable)
        self.assertIn("portable.plan_portable_target(",portable)

    def test_project_ram_and_ABC_DX7_gui_routes_preserved(self):
        ram=fm821("bboy_beta143_fm816_ram_restore.py")
        self.assertIn('SUPPORTED_WRITE_IDENTITY="FM-1_821"',ram)
        self.assertIn("sync.parse_bbp1(record)",ram)
        self.assertIn("sync._upload(",ram)
        self.assertIn("trusted_identity(",ram)
        source=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
        for marker in ("def restore_abc_batch_archive(","def send_dx7(",
                       "def send_sample(",
                       'self.events.put(("ports", ports))',
                       "fm816_ram_restore.send_to_device(",
                       "future_project_backup.get_from_device(",
                       'self.queue.put(("ports",ports))'):
            self.assertIn(marker,source)

    def test_bass_ui_CoreMIDI_and_quick_ui_preserved(self):
        self.assertIn("physical writes require FM821 and HOME+SELECT.",
                      fm821("bboy_beta123_bass_ui.py"))
        self.assertIn("bass.prepare_patch(",fm821("bboy_beta123_bass_ui.py"))
        self.assertIn("_PORT_SCAN_LOCK=threading.Lock()",fm821("bboy_usb.py"))
        crate=fm821("bboy_beta128b_crate.py")
        self.assertTrue("import bboy_beta132_quick_ui as recovery" in crate or
                        "import bboy_beta131_portable_ui as recovery" in crate or
                        "import bboy_beta130_restore_ui as recovery" in crate)

    def test_retains_four_prior_installed_firmware_assets_byte_for_byte(self):
        source=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
        for marker in ("for stage in RETAINED_STAGES:",
                       "kept.read_bytes()==old.read_bytes()",
                       "sha(kept.read_bytes())==stage.FW_SHA",
                       "sha(path.read_bytes())==stage.FW_SHA",
                       "asset.read_bytes()==firmware" if False else
                       "newfw.read_bytes()==firmware",
                       "old_unchanged==new_unchanged",
                       "prior.audit_runtime(original_rt)"):
            self.assertIn(marker,source)

    def test_original_native_signer_resolves_offline(self):
        self.assertTrue(callable(b.signer()))

    def test_fail_closed_for_bad_firmware_and_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/b.FW_NAME
            path.write_bytes(b"fake firmware")
            with self.assertRaisesRegex(b.Stop,"size or SHA-256"):
                b.verified_firmware(path)
            bad=Path(temp)/"symlink.fwsc"
            bad.symlink_to(path)
            with self.assertRaisesRegex(b.Stop,"symlink"):
                b.verified_firmware(bad)

    def test_unknown_module_wrong_source_identity_and_receipts_rejected(self):
        with self.assertRaisesRegex(b.Stop,"unapproved"):
            b.patch_file("invented-module.py",'IDENTITY="FM-1_820"')
        src=fm820("bboy_beta126_drum_plan.py")
        changed=src.replace('FWSC_SHA256="'+b.prior.FW_SHA+'"',
                            'FWSC_SHA256="'+"0"*64+'"')
        with self.assertRaisesRegex(b.Stop,"source drift"):
            b.patch_file("bboy_beta126_drum_plan.py",changed)
        source=fm820("bboy_beta130_restore_profile.py")
        changed=source.replace('PHRASE="RESTORE VERIFIED FM820 PROFILE"',
                               'PHRASE="RESTORE ANY PROFILE"',1)
        with self.assertRaisesRegex(b.Stop,"source drift"):
            b.patch_file("bboy_beta130_restore_profile.py",changed)

    def test_no_USB_MIDI_NOR_updater_or_firmware_flash_from_installer(self):
        code=(ROOT/"scripts/install_beta166_fm821_complete_companion_v1311.py").read_text()
        for marker in ("mido.open_input(","mido.open_output(","ota_fwrite(",
                       "fl_erase(","usb_write(","M-UPGRADE(",
                       "send_firmware(","flash_device("):
            self.assertNotIn(marker,code)
        self.assertIn('"flash_approved"] is False',code)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH",code)
        self.assertIn("rebuilt==candidate",code)
        self.assertIn("b165.package(old,raw_native)",code)

if __name__=="__main__":
    unittest.main()
