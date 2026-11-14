"""Offline full Companion 1.3.6 regression tests; never enumerate MIDI."""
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
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta150_fm817_companion_v136 as b


def v135(name):
    """Synthesize source patched by installed 1.3.5 from audited repo inputs.

    1.3.4's project and crate source were prepared by older clone installers,
    not stored as final runtime files in the repository; model those exact
    prior literal transformations before applying 1.3.5 and 1.3.6 patches.
    """
    source=(ROOT/"companion"/name).read_text(encoding="utf-8")
    if name in b.prior.PATCHED:
        if name in ("beta100_sample_swap.py",
                    "beta101_recovery.py","beta110_dx7_swap.py"):
            source=source.replace("FM-1_811","FM-1_816")
        if name=="bboy_projectui.py":
            source=source.replace(
                "rec,_=sync.get_from_device(inp,out,lambda a,b:self.queue.put(('progress',(a,b))))",
                "rec,_=future_project_backup.get_from_device(inp,out,lambda a,b:self.queue.put(('progress',(a,b))))")
            source=source.replace(
                "import bboy_projectfile as projects\n",
                "import bboy_projectfile as projects\n"
                "import bboy_beta137_project_backup as future_project_backup\n")
            source=source.replace(
                "sync.send_to_device(inp,out,record,lambda a,b:self.queue.put(('progress',(a,b))))",
                "fm816_ram_restore.send_to_device(inp,out,record,lambda a,b:self.queue.put(('progress',(a,b))))")
            source=source.replace(
                "import bboy_projectfile as projects\n",
                "import bboy_projectfile as projects\n"
                "import bboy_beta143_fm816_ram_restore as fm816_ram_restore\n")
        if name=="bboy_beta128b_crate.py":
            source=source.replace(
                "import bboy_beta128b_recovery as recovery",
                "import bboy_beta132_quick_ui as recovery")
            source=source.replace("Companion 1.2.8B","Companion 1.3.4")
        # The 1.3.4 Bank Transfer tab includes the 1.2.7 drum completion
        # hook; the source repository preserves older original files.
        source=b.prior.patch_file(name,source)
    return source


def v136(name):
    return b.patch_file(name,v135(name))


class FM817CompleteCompatibility(unittest.TestCase):
    def test_distinct_complete_installed_parent_and_no_overwrite(self):
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertTrue(b.DEST.name.startswith("B-Boy Companion Beta 1.3.6"))
        self.assertIn("shutil.copytree(source,staged,symlinks=True)",
                      (ROOT/"scripts/install_beta150_fm817_companion_v136.py").read_text())
        self.assertIn("need(orig==clone,",
                      (ROOT/"scripts/install_beta150_fm817_companion_v136.py").read_text())
        self.assertEqual(len(b.FILES),len(set(b.FILES)))
        self.assertEqual(len(b.COVERAGE),10)

    def test_old_fm816_library_marker_is_accepted_without_rewriting(self):
        source=v136("bboy_beta129_profiles.py")
        self.assertIn('info.get("device_identity") in ("FM-1_816",IDENTITY)',source)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816",IDENTITY)',source)
        self.assertIn('data.get("firmware_identity")==IDENTITY',source)
        self.assertIn('"device_identity":IDENTITY',source)
        self.assertIn('SCHEMA="BBOY-FM816-PROFILE-BACKUP-V1"',source)
        ast.parse(source)

    def test_real_library_parser_reuses_old_folder_without_mutation(self):
        # Load the exact patched Python source (not a reimplemented parser).
        src=v136("bboy_beta129_profiles.py")
        module=types.ModuleType("_fm817_lib_compat_fixture")
        module.__file__=str(ROOT/"companion/bboy_beta129_profiles.py")
        exec(compile(src,module.__file__,"exec"),module.__dict__)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            marker=root/module.MARKER
            (root/"profiles").mkdir()
            raw=(json.dumps({"schema":module.LIBRARY_SCHEMA,
                             "device_identity":"FM-1_816",
                             "profiles_directory":"profiles",
                             "created_utc":"20261110T100000000000Z"})+"\n")
            marker.write_text(raw)
            self.assertEqual(module.library(root),(root,True))
            self.assertEqual(module.resolve_backup_selection(root),
                             (root,True,None,False))
            (root/"profiles"/"Main"/"snapshots").mkdir(parents=True)
            self.assertEqual(module.resolve_backup_selection(root/"profiles"/"Main"),
                             (root,True,"Main",False))
            self.assertEqual(marker.read_text(),raw,
                             "FM816 backup marker must remain untouched")
            for device in ("FM-1_814","FM-1_812","unknown"):
                marker.write_text(raw.replace("FM-1_816",device))
                with self.subTest(device=device), self.assertRaises(module.Stop):
                    module.library(root)
            marker.write_text(raw.replace("FM-1_816","FM-1_817"))
            self.assertEqual(module.library(root),(root,True))

    def test_restored_archived_metadata_distinct_from_live_identity(self):
        ctrl=v136("bboy_beta130_restore_profile.py")
        self.assertIn('PHRASE="RESTORE VERIFIED FM817 PROFILE"',ctrl)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816",IDENTITY)',ctrl)
        self.assertIn('captured["firmware_identity"]==IDENTITY',ctrl)
        self.assertIn('receipt.get("firmware_identity")==IDENTITY',ctrl)
        self.assertIn('profiles.verify_snapshot(',ctrl)
        self.assertIn('drum_plan.firmware_plain(',ctrl)
        self.assertIn('profiles.save_snapshot(',ctrl)
        self.assertIn('"I ACCEPT FM817 APP FLASH RISK"',ctrl)
        panel=v136("bboy_beta130_restore_ui.py")
        self.assertIn("restore.PHRASE",panel)
        self.assertIn("restore.execute(",panel)
        self.assertIn("self.root.after(110,self._poll_restore)",panel)

    def test_drums_current_ui_and_actual_sender_have_same_consent(self):
        ui=v136("bboy_beta127_drum_ui.py")
        sender=v136("beta126_drum_swap.py")
        self.assertIn('WRITER_CONSENT="I ACCEPT FM817 APP FLASH RISK"',ui)
        self.assertIn('typed=="I ACCEPT FM817 APP FLASH RISK"',sender)
        self.assertIn('IDENTITY="FM-1_817"',sender)
        self.assertIn("workflow.prepare_wav(",ui)
        self.assertIn("source_reads=source_reads",ui)
        self.assertIn("live.send(transition,port,WRITER_CONSENT,",ui)
        self.assertNotIn("Select previously audited FM816 FWSC",ui)
        self.assertNotIn("I ACCEPT FM816 APP FLASH RISK",ui+sender)

    def test_advanced_original_drum_lab_uses_same_FM817_consent(self):
        ui=v136("bboy_beta126_drum_ui.py")
        ast.parse(ui)
        self.assertIn('PHRASE="I ACCEPT FM817 APP FLASH RISK"',ui)
        self.assertIn("return live.send(current,port,typed,",ui)
        self.assertIn("plan.firmware_plain(",ui)
        self.assertIn("Select exact reviewed FM817 FWSC",ui)
        self.assertNotIn("I ACCEPT FM816 APP FLASH RISK",ui)
        self.assertNotIn("TRANSFER one drum to FM816",ui)

    def test_portable_preview_uses_FM817_hash_and_retains_original_codec(self):
        panel=v136("bboy_beta131_portable_ui.py")
        self.assertIn('firmware_identity="FM-1_817"',panel)
        self.assertIn("firmware_sha256=pinned.FWSC_SHA256",panel)
        self.assertIn('transport_abi="BBOY-FM816-EXACT-PAD-0x05"',panel)
        self.assertIn("Current registered target: FM-1_817",panel)
        encoded=(ROOT/"companion/bboy_beta131_portable_profile.py").read_text()
        self.assertIn("FM816-RAW-SAMPLE-ULAW-76800",encoded)
        self.assertIn("def plan_portable_target(",encoded)
        self.assertIn('"physical_transfer_authorized":False',encoded)

    def test_both_gui_midi_refreshes_and_project_bbP1_ram_writer_preserved(self):
        banks=v136("bboy_beta120_banks.py")
        project=v136("bboy_projectui.py")
        self.assertIn("self.events.put((\"ports\", ports))",banks)
        self.assertIn('self.queue.put(("ports",ports))',project)
        self.assertIn("fm816_ram_restore.send_to_device(",project)
        self.assertIn("future_project_backup.get_from_device(",project)
        self.assertIn("FM817 project backup",project)
        self.assertIn("threading.Thread(target=work",project)
        # This was a genuine B149 installer bug: the FM811 version
        # replacement accidentally lived under the USB helper branch
        # instead of the Bank Transfer branch. The repository fixture
        # preserves that mistake, so assert the real legacy strings are
        # gone, not merely that a newly inserted title mentions FM817.
        self.assertTrue("FM-1_817" in banks,
                        "Bank Transfer still lacks FM817 version text")
        self.assertTrue("FM-1_811" not in banks and "FM-1_816" not in banks,
                        "Bank Transfer still advertises an obsolete firmware")
        self.assertNotIn("Writing requires installed FM-1_811",banks)
        self.assertNotIn("The device must be running FM-1_811",banks)
        self.assertNotIn("Requires FM-1_811",banks)
        # The full installed 1.3.5 Bank Transfer was extended by the
        # Beta124 batch installer; the repository retains the pre-merge
        # Bank Transfer source, so this synthetic unit fixture does not
        # contain the installed app's dynamically injected ABC method.
        self.assertIn("def send_sample(self):",banks)
        self.assertIn("def send_dx7(self):",banks)

    def test_original_bank_source_exercises_fm811_compatibility_regression(self):
        # This is based on the real original BankTransferTab in the
        # repository, before its 1.2.7 complete-app installer upgrades.
        original=(ROOT/"companion/bboy_beta120_banks.py").read_text()
        self.assertIn("FM-1_811",original)
        patched=v136("bboy_beta120_banks.py")
        self.assertIn("FM-1_817",patched)
        self.assertNotIn("FM-1_811",patched)
        self.assertNotIn("FM-1_816",patched)
        self.assertIn("self.events.put((\"ports\", ports))",patched)
        self.assertIn("def send_sample(",patched)
        self.assertIn("def send_dx7(",patched)

    def test_installed_project_ui_already_updated_is_valid_noop(self):
        # Regression from the real owner's 15/15 Mac test PASS followed
        # by --check STOP: the installed 1.3.5 project page had already
        # received its FM817 captions from earlier Companion installers.
        # The patch must accept an already-correct page without changing
        # its byte contents, but reject missing read/write/MIDI routes.
        ready=v136("bboy_projectui.py")
        self.assertIn("FM817",ready)
        self.assertIn("fm816_ram_restore.send_to_device(",ready)
        self.assertIn("future_project_backup.get_from_device(",ready)
        self.assertIn('self.queue.put(("ports",ports))',ready)
        self.assertEqual(b.patch_file("bboy_projectui.py",ready),ready)
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_projectui.py",
                         ready.replace("future_project_backup.get_from_device(",
                                       "legacy_broken_backup("))
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_projectui.py",
                         ready.replace('self.queue.put(("ports",ports))',
                                       'pass # disabled worker refresh'))

    def test_installed_projects_with_extra_old_version_labels_are_normalised(self):
        # 17/17 owner tests passed, but the real installed 1.3.5 module
        # contained legacy FM751/752 text not covered by earlier exact
        # full-sentence substitutions. Simulate an extra caption that
        # appears only in an installed-app revision, not the repo fixture.
        ready=v136("bboy_projectui.py")
        unexpected=ready + (
            "\n# Historic doc: FM-1_751 is a previous hardware identity.\n"
            "_legacy_project_help = 'Choose FM-1_751 or FM-1_752 for legacy USB.'\n"
        )
        corrected=b.patch_file("bboy_projectui.py",unexpected)
        self.assertTrue(b.obsolete_project_ui_literals(unexpected))
        self.assertEqual(b.obsolete_project_ui_literals(corrected),[])
        self.assertIn("Choose FM-1_817 or FM-1_817",corrected)
        # No source-comment, transport, or project-archive mutation.
        self.assertIn("# Historic doc: FM-1_751",corrected)
        self.assertIn("fm816_ram_restore.send_to_device(",corrected)
        self.assertIn("future_project_backup.get_from_device(",corrected)
        self.assertIn('self.queue.put(("ports",ports))',corrected)
        self.assertEqual(b.patch_file("bboy_projectui.py",corrected),corrected)
        ast.parse(corrected)

    def test_project_legacy_id_in_live_comparison_requires_manual_review(self):
        ready=v136("bboy_projectui.py")
        suspicious=ready + "\nif 'FM-1_751' == 'FM-1_817': pass\n"
        with self.assertRaisesRegex(b.Stop,"logic comparison"):
            b.patch_file("bboy_projectui.py",suspicious)

    def test_installed_app_reports_all_independent_module_patch_errors(self):
        # The app on the owner's Mac may contain additional historical
        # revisions that the repo's synthetic fixtures don't reproduce.
        # Show ALL relevant installed-module differences in one read-only
        # STOP instead of playing whack-a-mole across repeated pulls.
        names=("bboy_projectui.py","bboy_beta129_profiles.py")
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in names:
                (root/name).write_text("unchanged original")
            with (patch.object(b,"FILES",names),
                  patch.object(b,"patch_file",side_effect=[
                      b.Stop("unexpected project label"),
                      b.Stop("unsupported profile marker")])):
                with self.assertRaises(b.Stop) as context:
                    b.prepare_modules(root)
            message=str(context.exception)
            for item in names:
                self.assertIn(item,message)
            self.assertIn("source patch incompatibilities (2)",message)
            self.assertIn("unexpected project label",message)
            self.assertIn("unsupported profile marker",message)
            for name in names:
                self.assertEqual((root/name).read_text(),"unchanged original")

    def test_idempotent_ui_exception_cannot_disable_fm817_runtime_audit(self):
        source=(ROOT/"scripts/install_beta150_fm817_companion_v136.py").read_text()
        self.assertIn("LABEL_ONLY_IDEMPOTENT=(",source)
        self.assertIn('name in LABEL_ONLY_IDEMPOTENT',source)
        self.assertIn("full original A/B/C batch + DX7/Sample transfer controls missing",
                      source)
        self.assertIn('FM817 project RAM upload or firmware-neutral read-only backup missing',
                      source)
        self.assertIn('FM817 project RAM upload, read-only save, or Tk-safe refresh missing',
                      source)
        self.assertIn('complete installed Bank Transfer retains obsolete firmware identity',
                      source)

    def test_Bass_ui_no_longer_advertises_retired_FM812_firmware(self):
        ui=v136("bboy_beta123_bass_ui.py")
        ast.parse(ui)
        self.assertIn("FM817 BASS",ui)
        self.assertIn("physical writes require FM817 and HOME+SELECT.",ui)
        self.assertIn("bass.prepare_patch(",ui)
        self.assertIn("wire.inspect_bank(",ui)
        self.assertNotIn("FM811 cannot accept BBS1",ui)
        self.assertNotIn("physical writes require FM812",ui)

    def test_old_profile_dialog_advertises_current_live_firmware(self):
        ui=v136("bboy_beta129_backup_ui.py")
        self.assertIn("profiles.resolve_backup_selection(path)",ui)
        self.assertIn("profiles.library(root)",ui)
        self.assertIn("list_snapshots(",ui)
        self.assertNotIn("connected FM816",ui)
        self.assertIn("connected FM817",ui)

    def test_all_mutation_files_produce_valid_ast_and_no_noops(self):
        for name in b.FILES:
            with self.subTest(name=name):
                before=v135(name)
                after=b.patch_file(name,before)
                ast.parse(after)
                self.assertNotEqual(before,after)

    def test_all_critical_live_clients_remain_FM817_only(self):
        for name in b.prior.ID_MODULES:
            source=v135(name)
            if name in b.FILES:
                source=b.patch_file(name,source)
            with self.subTest(name=name):
                self.assertNotIn('IDENTITY="FM-1_816"',source)
                self.assertNotIn("IDENTITY='FM-1_816'",source)
                self.assertNotIn("SUPPORTED_WRITE_IDENTITY=\"FM-1_816\"",source)
        self.assertEqual(b.prior.FM817_FW_SHA,
          "d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19")

    def test_unknown_or_drifted_source_fails_closed(self):
        with self.assertRaises(b.Stop):
            b.patch_file("does_not_exist.py","")
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_beta129_profiles.py",
                         v135("bboy_beta129_profiles.py").replace(
                             'info.get("device_identity")==IDENTITY,',
                             'info.get("device_identity")=="FM-1_817",'))
        with self.assertRaises(b.Stop):
            b.patch_file("beta126_drum_swap.py",
                         v135("beta126_drum_swap.py").replace(
                             "I ACCEPT FM816 APP FLASH RISK","I ACCEPT OTHER RISK"))

    def test_installer_never_opens_midi_or_writes_firmware(self):
        src=(ROOT/"scripts/install_beta150_fm817_companion_v136.py").read_text()
        for text in ("mido.open_input(","mido.open_output(",
                     "bboy_usb.probe_identity(", "ota_fwrite(",
                     "M-UPGRADE(", "nor_erase(", "usb_write("):
            self.assertNotIn(text,src)
        self.assertIn("audit_runtime(",src)
        self.assertIn('len(modules)>=40',src)
        self.assertIn("ACTIVE_LIVE=(",src)
        self.assertIn("LEGACY_FORMATS=(",src)


if __name__=="__main__":
    unittest.main()
