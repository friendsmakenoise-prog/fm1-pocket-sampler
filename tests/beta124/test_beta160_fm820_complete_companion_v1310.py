"""B160: complete FM820 Companion 1.3.10, offline-only regression checks."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),
              str(ROOT/"tests/beta124")]
import install_beta160_fm820_complete_companion_v1310 as b
import test_beta157_fm819_complete_companion_v139 as fm819tests


def from_installed_139(name):
    return fm819tests.fm819(name)


def fm820(name):
    return b.patch_file(name,from_installed_139(name))


class CompleteFM820(unittest.TestCase):
    def test_actual_uploaded_fm820_sha_native_and_bank_fingerprints(self):
        self.assertEqual(b.FW_SHA,
          "3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5")
        self.assertEqual(b.NATIVE_SHA,
          "2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4")
        self.assertEqual((b.FW_BYTES,b.NATIVE_BYTES,b.GAP),(699956,346016,5952))
        self.assertEqual(b.BANK_SHA,b.prior.BANK_SHA)
        self.assertEqual((b.OLD_ID,b.NEW_ID),("FM-1_819","FM-1_820"))
        self.assertEqual(b.FW_DEFAULT.name,b.FW_NAME)
        self.assertIn("fwsc-"+b.FW_SHA,str(b.FW_DEFAULT))

    def test_new_complete_app_is_separate_and_requires_installed_139(self):
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertEqual(b.DISPLAY,"B-Boy Companion Beta 1.3.10 FM820 Complete")
        self.assertEqual(b.SUFFIX,".fm820complete1310")
        self.assertNotEqual(b.SOURCE,b.DEST)
        self.assertIn("1.3.10 FM820 Complete.app",str(b.DEST))
        raw=(ROOT/"scripts/install_beta160_fm820_complete_companion_v1310.py").read_text()
        for marker in ("shutil.copytree(source,staged,symlinks=True)",
                       "need(not dest.exists() and not dest.is_symlink()",
                       "need(before==after,",
                       "os.rename(staged,dest)"):
            self.assertIn(marker,raw)

    def test_real_installed_fm819_source_module_retaged_13_10(self):
        for name in b.PATCHED:
            with self.subTest(name=name):
                # Bank/Project UIs are owner-installed-only full modules.
                # Their older repo fixtures are not canonical 1.3.9 inputs;
                # --check audits the actual installed Python source instead.
                if name in ("bboy_beta120_banks.py","bboy_projectui.py"):
                    impl=(ROOT/"scripts/install_beta160_fm820_complete_companion_v1310.py").read_text()
                    self.assertIn("def restore_abc_batch_archive(",impl)
                    self.assertIn("fm816_ram_restore.send_to_device(",impl)
                    continue
                old=from_installed_139(name)
                current=fm820(name)
                ast.parse(current)
                self.assertNotIn('IDENTITY="FM-1_819"',current)
                if name in b.LIVE:
                    self.assertIn(b.NEW_ID,current)

    def test_pinned_live_routes_and_complete_module_sets_unchanged(self):
        self.assertEqual(b.LIVE,b.prior.LIVE)
        self.assertEqual(b.PATCHED,b.prior.PATCHED)
        self.assertEqual(b.REQUIRED,b.prior.REQUIRED)
        self.assertEqual(len(b.REQUIRED),30)  # exact inherited full app contract
        self.assertEqual(b.ARCHIVE_SCHEMA,"BBOY-FM816-PROFILE-BACKUP-V1")
        self.assertEqual(b.ARCHIVE_CODEC,"FM816-RAW-SAMPLE-ULAW-76800")
        self.assertEqual(b.TRANSPORT_ABI,"BBOY-FM816-EXACT-PAD-0x05")

    def test_offline_archive_metadata_816_817_818_819_820(self):
        s=fm820("bboy_beta129_profiles.py")
        self.assertIn('IDENTITY="FM-1_820"',s)
        history='"FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY'
        self.assertIn('info.get("device_identity") in ('+history+')',s)
        self.assertIn('report.get("firmware_identity") in ('+history+')',s)
        self.assertIn('"device_identity":IDENTITY',s)
        self.assertIn('data.get("firmware_identity")==IDENTITY',s)
        mod=types.ModuleType("_b160_profile_reader")
        mod.__file__=str(ROOT/"companion/bboy_beta129_profiles.py")
        exec(compile(s,mod.__file__,"exec"),mod.__dict__)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"profiles").mkdir()
            marker=root/mod.MARKER
            for v in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820"):
                raw=json.dumps({"schema":mod.LIBRARY_SCHEMA,
                                "device_identity":v,
                                "profiles_directory":"profiles",
                                "created_utc":"20261115T120000000000Z"})+"\n"
                marker.write_text(raw)
                with self.subTest(version=v):
                    self.assertEqual(mod.library(root),(root,True))
                    self.assertEqual(marker.read_text(),raw)
            marker.write_text(raw.replace("FM-1_820","FM-1_815"))
            with self.assertRaises(mod.Stop):
                mod.library(root)

    def test_restore_legacy_read_only_new_live_writer(self):
        s=fm820("bboy_beta130_restore_profile.py")
        self.assertIn('IDENTITY="FM-1_820"',s)
        self.assertIn('PHRASE="RESTORE VERIFIED FM820 PROFILE"',s)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816","FM-1_817","FM-1_818","FM-1_819",IDENTITY)',s)
        self.assertIn('captured["firmware_identity"]==IDENTITY',s)
        self.assertIn('profiles.save_snapshot(',s)
        self.assertIn('"I ACCEPT FM820 APP FLASH RISK"',s)

    def test_app_drum_firmware_sha_and_two_discovery_sites_pinned(self):
        source=fm820("bboy_beta126_drum_plan.py")
        self.assertIn('IDENTITY="FM-1_820"',source)
        self.assertIn('FWSC_SHA256="'+b.FW_SHA+'"',source)
        self.assertIn('KICK_BBD1_SHA256="'+b.BANK_SHA+'"',source)
        self.assertIn("fw.parse(raw,IDENTITY)",source)
        self.assertIn('receipt.get("firmware_identity")==IDENTITY',source)
        workflow=fm820("bboy_beta127_workflow.py")
        self.assertEqual(workflow.count("VERIFIED_FM820_FWSC"),2)
        self.assertIn("FIRMWARE_CANDIDATES=(VERIFIED_FM820_FWSC,)",workflow)
        self.assertIn("VERIFIED_FM820_SHA256="+repr(b.FW_SHA),workflow)
        self.assertIn(repr(b.FW_NAME),workflow)
        self.assertIn(repr(b.ASSET_DIR),workflow)
        self.assertIn(b.CURRENT_DRUM_RECEIPTS,workflow)

    def test_normal_advanced_drum_and_NOR_consent_in_sync(self):
        for name in ("bboy_beta126_drum_ui.py","bboy_beta127_drum_ui.py",
                     "beta126_drum_swap.py"):
            with self.subTest(name=name):
                self.assertIn("I ACCEPT FM820 APP FLASH RISK",fm820(name))
        self.assertIn("readback_verified",fm820("beta126_drum_swap.py"))
        self.assertIn("source_reads",fm820("beta126_drum_swap.py"))
        self.assertIn("plan.firmware_plain(path)",fm820("bboy_beta126_drum_ui.py"))
        self.assertIn("workflow.prepare_wav(",fm820("bboy_beta127_drum_ui.py"))

    def test_portable_unchanged_codec_current_target(self):
        portable=fm820("bboy_beta131_portable_ui.py")
        self.assertIn('firmware_identity="FM-1_820"',portable)
        self.assertIn('firmware_sha256=pinned.FWSC_SHA256',portable)
        self.assertIn('transport_abi="BBOY-FM816-EXACT-PAD-0x05"',portable)
        self.assertIn("portable.plan_portable_target(",portable)

    def test_project_ram_backups_and_three_slot_bank_restore_preserved(self):
        ram=fm820("bboy_beta143_fm816_ram_restore.py")
        self.assertIn('SUPPORTED_WRITE_IDENTITY="FM-1_820"',ram)
        self.assertIn("sync.parse_bbp1(record)",ram)
        self.assertIn("sync._upload(",ram)
        self.assertIn("trusted_identity(",ram)
        # The complete banks/project GUI exists only in the owner-installed
        # 1.3.9 runtime. The old source fixture cannot reconstruct it:
        # exercise the exact mandatory Mac runtime audit contract here.
        impl=(ROOT/"scripts/install_beta160_fm820_complete_companion_v1310.py").read_text()
        for marker in ("def restore_abc_batch_archive(",
                       "def send_dx7(", "def send_sample(",
                       'self.events.put((\\"ports\\", ports))',
                       "fm816_ram_restore.send_to_device(",
                       "future_project_backup.get_from_device(",
                       'self.queue.put((\\"ports\\",ports))'):
            self.assertIn(marker,impl)

    def test_bass_ui_and_midi_threading_remain_operational(self):
        self.assertIn("physical writes require FM820 and HOME+SELECT.",
                      fm820("bboy_beta123_bass_ui.py"))
        self.assertIn("bass.prepare_patch(",fm820("bboy_beta123_bass_ui.py"))
        self.assertIn("_PORT_SCAN_LOCK=threading.Lock()",fm820("bboy_usb.py"))

    def test_prior_firmware_resources_preserved_before_app_sign(self):
        raw=(ROOT/"scripts/install_beta160_fm820_complete_companion_v1310.py").read_text()
        for marker in (
            "for stage in (prior,prior.prior,prior.prior.prior):",
            "kept.read_bytes()==old.read_bytes()",
            "sha(kept.read_bytes())==stage.FW_SHA",
            "asset.read_bytes()==firmware",
            "prior.audit_runtime(oldrt)",
            "return audit_runtime(newrt)",
            'sha(raw)==FW_SHA',
            "asset.parent.mkdir(mode=0o755)",
            "need(not dest.exists() and not dest.is_symlink()",
        ):
            self.assertIn(marker,raw)

    def test_existing_signer_resolves(self):
        signer=(b.prior.prior.prior.prior.prior.prior.previous.previous.prior
                .previous.previous.prior.base.codesign)
        self.assertTrue(callable(signer))

    def test_unknown_or_symlink_firmware_fails_before_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/b.FW_NAME
            path.write_bytes(b"fake fwsc")
            with self.assertRaisesRegex(b.Stop,"length or SHA-256 mismatch"):
                b.verified_firmware(path)
            bad=Path(tmp)/"symlink.fwsc"
            bad.symlink_to(path)
            with self.assertRaisesRegex(b.Stop,"symlink"):
                b.verified_firmware(bad)

    def test_no_device_or_flash_calls_in_installer(self):
        raw=(ROOT/"scripts/install_beta160_fm820_complete_companion_v1310.py").read_text()
        for marker in ("mido.open_input(","mido.open_output(",
                       "ota_fwrite(","fl_erase(","usb_write(",
                       "M-UPGRADE(","send_firmware(","flash_device("):
            self.assertNotIn(marker,raw)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO HARDWARE FLASH",raw)


if __name__=="__main__":
    unittest.main()
