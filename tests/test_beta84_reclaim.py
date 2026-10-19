from __future__ import annotations
import unittest,pathlib,importlib.util,subprocess,shutil,tempfile,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/baselines/bboy_fm769_source.c'
CP=ROOT/'hardware/ac791n/tools/beta84_reclaim_controls.py'
spec=importlib.util.spec_from_file_location('bb84',CP);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class TestBeta84(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.old=P.read_text();cls.new=mod.patch(cls.old)
    def test_01_baseline_sha(self):self.assertEqual(mod.sha(self.old),mod.PARENT_SHA)
    def test_02_target_sha(self):self.assertEqual(mod.sha(self.new),mod.TARGET_SHA)
    def test_03_reversible(self):self.assertEqual(mod.shadow(self.new),self.old)
    def test_04_fail_closed(self):
        with self.assertRaises(ValueError):mod.patch(self.old+'x')
    def test_05_pinned_marker_layout(self):
        for m in ('BBOY VM FINGERPRINT READONLY 992','BBOY VM PAGE AUDIT READONLY 993','BBOY PHYSICAL READ CONTROL 994'):
            self.assertEqual(self.old.count(m),self.new.count(m))
    def test_06_all_requests_present(self):
        for s in ('bb697_probe_service(void)','bb698_scan_service(void)','bb699_control_service(void)','bb72_sync_service()','bb_recovery_ota_service()'):
            self.assertIn(s,self.new)
    def test_07_protected_flash_calls_unchanged(self):
        for s in ('ota_fread(off,buf,count)','irq_save()','irq_restore(irq)','!flash_ok','!bb40_audio_idle()'):
            self.assertIn(s,self.new)
        self.assertEqual(self.old.count('ota_fread('),self.new.count('ota_fread('))
    def test_08_memory_budget_unchanged(self):
        r=(ROOT/'scripts/report-beta84-resources.py').read_text()
        for s in ('chain.MIN_FREE_APP','chain.MAX_RAM_DATA','chain.MAX_RAM_FAST'):
            self.assertIn(s,r)
    def test_09_only_three_legacy_replies(self):
        self.assertEqual(self.new.count('bb84_diag_prefix(wire,'),0)
        self.assertEqual(self.new.count('bb84_diag_finish(wire,'),3)
        self.assertEqual(self.old.count('bb84_diag_finish'),0)
    def test_10_reversible_unchanged_audio(self):self.assertEqual(mod.shadow(self.new),self.old)
    def test_11_native_75_usb_cases(self):
        cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('host C compiler not found')
        with tempfile.TemporaryDirectory() as tmp:
            outputs=[]
            for name in ('original','refactored'):
                src=ROOT/f'tests/beta84_harness_{name}.c'; exe=pathlib.Path(tmp)/name
                p=subprocess.run([cc,'-std=c99','-O2','-Werror','-Wno-unused-const-variable','-Wno-unused-variable',str(src),'-o',str(exe)],capture_output=True,text=True)
                self.assertEqual(p.returncode,0,p.stderr)
                q=subprocess.run([str(exe)],capture_output=True,text=True)
                self.assertEqual(q.returncode,0,q.stderr)
                self.assertEqual(len(q.stdout.splitlines()),75)
                outputs.append(q.stdout)
            self.assertEqual(outputs[0],outputs[1])
    def test_12_builder_chain(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta84_reclaim.py').read_text()
        for t in ('PIN_769','midi.patch(src769)','midi.shadow(full)','parent.main()',"TARGET='FM-1_770'"):
            self.assertIn(t,s)
        self.assertNotIn('MIN_FREE_APP=',s)
    def test_13_wrapper_contract(self):
        self.assertIn('report-beta84-resources.py',(ROOT/'scripts/build-beta84-reclaim-macos.sh').read_text())
        self.assertIn('Beta84_Reclaim_Review_Bundle.zip',(ROOT/'hardware/ac791n/tools/build_beta84_reclaim.py').read_text())
    def test_14_source_diff(self):
        s=(ROOT/'docs/Beta84_Exact_Source.diff').read_text()
        self.assertIn('bb84_diag_finish',s)
    def test_15_c_only_idle_diagnostics(self):
        part=self.new[self.new.index('static __attribute__((noinline)) void bb84_diag_finish'):self.new.index('static const char BB697_MARKER')]
        for banned in ('flash_write','ota_prog','ota_erase','malloc(','free('):self.assertNotIn(banned,part)
if __name__=='__main__':unittest.main()
