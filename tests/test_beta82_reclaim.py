from __future__ import annotations
import unittest, subprocess, tempfile, hashlib, pathlib, sys, importlib.util, shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/ac791n/baselines/bboy_fm767_source.c'
CTRL=ROOT/'hardware/ac791n/tools/beta82_reclaim_controls.py'
spec=importlib.util.spec_from_file_location('bb82',CTRL)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class TestReclaim(unittest.TestCase):
    def test_baseline_sha(self):self.assertEqual(mod.sha(SRC.read_text()),mod.PARENT_SHA)
    def test_deterministic_generation(self):self.assertEqual(mod.sha(mod.patch(SRC.read_text())),mod.TARGET_SHA)
    def test_reversible(self):self.assertEqual(mod.shadow(mod.patch(SRC.read_text())),SRC.read_text())
    def test_edits_limited(self):
        s=mod.patch(SRC.read_text());self.assertEqual(s.count('bb82_diag_read('),4);self.assertEqual(s.count('bb82_diag_hash('),4)
    def test_legacy_markers_retained(self):
        s=mod.patch(SRC.read_text())
        for val in ('BBOY VM FINGERPRINT READONLY 992','BBOY VM PAGE AUDIT READONLY 993','BBOY PHYSICAL READ CONTROL 994'):self.assertIn(val,s)
    def test_usb_operations_retained(self):
        s=mod.patch(SRC.read_text())
        for val in ('bb697_probe_service(void)','bb698_scan_service(void)','bb699_control_service(void)','bb72_sync_service()','bb_recovery_ota_service()'):self.assertIn(val,s)
    def test_addresses_preserved(self):
        s=mod.patch(SRC.read_text())
        for val in ('0x000A0000u','0x000B4000u','0x000C8000u','0x00004000u','0x00005000u'):self.assertIn(val,s)
    def test_read_guard_preserved(self):
        s=mod.patch(SRC.read_text())
        for val in ('!flash_ok','bb430_seq_running','bb40_preview.active','fm1_in.notes','!bb40_audio_idle()','irq_save()','irq_restore(irq)'):self.assertIn(val,s)
    def test_no_flash_write_added(self):
        helper=mod.HELPER
        for val in ('ota_fwrite','fl_write','fl_erase','ota_prog','ota_erase','malloc(','free('):self.assertNotIn(val,helper)
    def test_no_audio_or_display_edits(self):
        s=mod.patch(SRC.read_text());self.assertEqual(mod.shadow(s),SRC.read_text())
    def test_mock_usb_wires_match(self):
        cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('Host compiler not available')
        with tempfile.TemporaryDirectory() as td:
            outs=[]
            for label in ('original','refactored'):
                c=ROOT/f'tests/beta82_harness_{label}.c';exe=pathlib.Path(td)/label
                r=subprocess.run([cc,'-std=c99','-O2','-Wall','-Wextra',str(c),'-o',str(exe)],capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
                p=subprocess.run([str(exe)],capture_output=True,text=True)
                self.assertEqual(p.returncode,0,p.stderr)
                outs.append(p.stdout)
            self.assertEqual(outs[0],outs[1]);self.assertEqual(len(outs[0].splitlines()),75)
    def test_guard_script_unchanged_thresholds(self):
        s=(ROOT/'scripts/report-beta82-resources.py').read_text()
        self.assertIn('chain.MIN_FREE_APP',s);self.assertIn('chain.MAX_RAM_DATA',s);self.assertIn('chain.MAX_RAM_FAST',s)
    def test_builder_preserves_old_codes(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta82_reclaim.py').read_text()
        self.assertIn('PIN_767',s);self.assertIn('reclaim.patch(src767)',s);self.assertIn('reclaim.shadow(full)',s)
    def test_builder_uses_guarded_parent(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta82_reclaim.py').read_text()
        self.assertIn('parent.main()',s);self.assertNotIn('MIN_FREE_APP=',s)
    def test_declared_build_cmd(self):
        s=(ROOT/'scripts/build-beta82-reclaim-macos.sh').read_text();self.assertIn('report-beta82-resources.py',s)
if __name__=='__main__':unittest.main()
