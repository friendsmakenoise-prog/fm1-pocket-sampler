"""Offline full Companion 1.3.5 FM817 patch/clone tests. Never use MIDI."""
from __future__ import annotations

import ast
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta149_fm817_companion_v135 as b


class FM817FullCompanion(unittest.TestCase):
    def test_installer_inherits_complete_working_134_not_a_standalone_app(self):
        self.assertEqual(b.SOURCE,b.prior.DEST)
        self.assertEqual(b.DEST.suffix,".app")
        self.assertEqual(len(set(b.PATCHED)),len(b.PATCHED))
        self.assertIn("bboy_beta120_banks.py",b.PATCHED)
        self.assertIn("bboy_beta143_fm816_ram_restore.py",b.PATCHED)
        self.assertIn("beta126_drum_swap.py",b.PATCHED)
        self.assertIn("bboy_beta130_restore_profile.py",b.PATCHED)
        self.assertIn("bboy_beta129_profiles.py",b.PATCHED)
        self.assertIn("bboy_beta130_fm816_sample_restore.py",b.PATCHED)
        self.assertIn("bboy_beta130_fm816_dx7_restore.py",b.PATCHED)

    def test_original_ABC_and_DX7_and_drum_clients_receive_exact_FM817(self):
        for name in b.ID_MODULES:
            file=ROOT/"companion"/name
            self.assertTrue(file.is_file(),name)
            original=file.read_text()
            # The very old 1.1.0 transport scripts were upgraded during
            # installed Companion lineage: fixture reflects actual v1.3.4.
            if name in ("beta100_sample_swap.py","beta101_recovery.py",
                        "beta110_dx7_swap.py"):
                original=original.replace("FM-1_811","FM-1_816")
            with self.subTest(name=name):
                updated=b.patch_file(name,original)
                ast.parse(updated)
                self.assertIn("FM-1_817",updated)
                self.assertNotIn('IDENTITY="FM-1_816"',updated)
                self.assertNotIn("IDENTITY='FM-1_816'",updated)
                self.assertNotIn("IDENTITY = 'FM-1_816'",updated)

    def test_FM817_drum_planner_pins_exact_firmware_package(self):
        src=(ROOT/"companion/bboy_beta126_drum_plan.py").read_text()
        result=b.patch_file("bboy_beta126_drum_plan.py",src)
        self.assertIn('FWSC_SHA256="'+b.FM817_FW_SHA+'"',result)
        self.assertNotIn(b.ORIGINAL_FM816_FW_SHA,result)
        self.assertIn('IDENTITY="FM-1_817"',result)
        self.assertIn("KICK_BBD1_SHA256",result)
        self.assertIn("len(parts)==8",result)
        self.assertEqual(len(b.FM817_FW_SHA),64)

    def test_existing_fm816_profiles_remain_eligible_for_hash_validation(self):
        src=(ROOT/"companion/bboy_beta129_profiles.py").read_text()
        result=b.patch_file("bboy_beta129_profiles.py",src)
        self.assertIn('report.get("firmware_identity") in ("FM-1_816",IDENTITY)',result)
        self.assertIn('IDENTITY="FM-1_817"',result)
        self.assertIn("sha(path.read_bytes())",result)
        self.assertIn("decrypt_drum_raw(",result)
        self.assertIn("physical_USB_read_only",result)
        restored=b.patch_file(
            "bboy_beta130_restore_profile.py",
            (ROOT/"companion/bboy_beta130_restore_profile.py").read_text())
        self.assertIn('report.get("firmware_identity") in ("FM-1_816",IDENTITY)',restored)
        self.assertIn('captured["firmware_identity"]==IDENTITY',restored)

    def test_drum_workflow_discovers_only_proven_fm817_candidate(self):
        src=(ROOT/"companion/bboy_beta127_workflow.py").read_text()
        changed=b.patch_file("bboy_beta127_workflow.py",src)
        self.assertIn(b.FM817_FW_REL,changed)
        self.assertNotIn("beta126_fm816_manual_trial/",changed)
        self.assertNotIn("FM-1_816_DRUM_WRITER",changed)
        self.assertIn("Beta148_FM817_Drum_Backups",changed)

    def test_tk_callbacks_have_no_core_midi_port_enumeration(self):
        src=(ROOT/"companion/bboy_beta120_banks.py").read_text()
        result=b.patch_file("bboy_beta120_banks.py",src)
        ast.parse(result)
        self.assertEqual(result.count("bboy_usb.list_ports()"),1)
        select=result[result.index("    def _selected_port(self):"):
                      result.index("    def probe(self):")]
        self.assertNotIn("list_ports()",select)
        self.assertIn('self._port_refreshing',select)
        self.assertIn('self.port_select["values"]',select)
        self.assertIn('self.events.put(("ports", ports))',result)
        self.assertIn('threading.Thread(target=work, daemon=True).start()',result)
        self.assertIn('if kind in ("ports", "ports_error"):',result)

    def test_project_ui_refresh_also_never_probes_core_midi_inside_tk(self):
        # The owner's 1.3.4 has a second independent Tk port refresher:
        # Projects > Refresh USB ports (plus the 180ms startup timer).
        src=(ROOT/"companion/bboy_projectui.py").read_text()
        result=b.patch_file("bboy_projectui.py",src)
        ast.parse(result)
        self.assertEqual(result.count("bboy_usb.list_ports()"),1)
        self.assertIn('self.queue.put(("ports",ports))',result)
        self.assertIn('self._port_refreshing=True',result)
        self.assertIn('if kind in ("ports","ports_error"):',result)
        self.assertIn('threading.Thread(target=work,daemon=True).start()',result)
        self.assertNotIn("ports=bboy_usb.list_ports();self.inbox",result)
        self.assertIn('def upload(self):',result)
        self.assertIn("messagebox.askyesno('Replace FM-1 RAM song?'",result)

    def test_port_refreshes_are_serialised_in_shared_usb_helper(self):
        original=(ROOT/"companion/bboy_usb.py").read_text()
        updated=b.patch_file("bboy_usb.py",original)
        ast.parse(updated)
        self.assertIn("_PORT_SCAN_LOCK=threading.Lock()",updated)
        self.assertIn("with _PORT_SCAN_LOCK:",updated)
        self.assertIn("mido.get_input_names()",updated)
        self.assertIn("mido.get_output_names()",updated)
        self.assertIn("def probe_identity(",updated)
        self.assertIn("_ID_REQ=",updated)
        self.assertEqual(updated.count("def list_ports()->MidiPorts:"),1)

    def test_unknown_or_stale_paths_fail_closed(self):
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_usbsomething.py","FM-1_816")
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_beta130_fm816_dx7_restore.py","FM-1_815")
        src=(ROOT/"companion/bboy_beta126_drum_plan.py").read_text()
        with self.assertRaises(b.Stop):
            b.patch_file("bboy_beta126_drum_plan.py",
                         src.replace(b.ORIGINAL_FM816_FW_SHA,"deadbeef"))

    def test_installer_changes_no_full_app_firmware_or_user_files(self):
        text=(ROOT/"scripts/install_beta149_fm817_companion_v135.py").read_text()
        required=("shutil.copytree(source,staged,symlinks=True)",
                  "need(before==after,",
                  "os.rename(staged,destination)",
                  "not destination.exists()",
                  "prior.runtime(app)")
        for marker in required:
            self.assertIn(marker,text)
        forbidden=("mido.open_input(", "mido.open_output(", "bboy_usb.probe_identity(",
                   "M-UPGRADE(", "nor_erase(", "ota_fwrite(", "usb_write(")
        for marker in forbidden:
            self.assertNotIn(marker,text)
        self.assertIn("FM-1_817",text)
        self.assertIn("FM-1_816",text)


if __name__=="__main__":
    unittest.main()
