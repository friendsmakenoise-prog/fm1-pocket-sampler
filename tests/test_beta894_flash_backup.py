import importlib.util, pathlib, tempfile, unittest
P=pathlib.Path(__file__).resolve().parents[1]/'scripts/report-beta894-double-backup.py'
spec=importlib.util.spec_from_file_location('beta894_flash_backup',P)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class StageLTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.d=pathlib.Path(self.t.name)
        self.p=self.d/'one.bin';self.q=self.d/'two.bin'
        self.data=b'\xff'*mod.FLSIZE
    def put(self,a=None,b=None):
        self.p.write_bytes(self.data if a is None else a)
        self.q.write_bytes(self.data if b is None else b)
    def test_dual_reads_pass(self):
        self.put();self.assertEqual(mod.compare_backups(self.p,self.q),self.data)
    def test_different_contents_stop(self):
        d=bytearray(self.data);d[0x99000]=0
        self.put(b=bytes(d))
        with self.assertRaisesRegex(ValueError,'DIFFER'):mod.compare_backups(self.p,self.q)
    def test_bad_size_stop(self):
        self.put(a=self.data[:-1]);
        with self.assertRaisesRegex(ValueError,'size'):mod.compare_backups(self.p,self.q)
    def test_same_path_stop(self):
        self.put()
        with self.assertRaisesRegex(ValueError,'TWO distinct'):mod.compare_backups(self.p,self.p)
    def test_symlink_stop(self):
        self.put();self.q.unlink();self.q.symlink_to(self.p)
        with self.assertRaisesRegex(ValueError,'TWO distinct|symlink'):mod.compare_backups(self.p,self.q)
    def test_flash_size_stop(self):
        with self.assertRaisesRegex(ValueError,'exactly 1MiB'):mod.analyse_flash(self.data[:-1])
    def test_unsafe_candidates_never_approved(self):
        text='\n'.join(mod.analyse_flash(self.data,b'\xff'*0x93000))
        self.assertIn('stock VM owns this address range; NOT available for writes',text)
        self.assertIn('BLOCKED; potential stock-settings ownership',text)
        self.assertIn('0/143 firmware sectors differ',text)
    def test_non_ff_occupied_detected(self):
        d=bytearray(self.data);d[0x99000]=0;d[0x9cFFF]=0
        text='\n'.join(mod.analyse_flash(bytes(d)))
        self.assertIn('CONTAINS NON-FF DATA',text)
        self.assertIn('2 occupied / 4 sectors',text)
    def test_unchanged_protected_boot_only_reports(self):
        d=bytearray(self.data);d[0x100]=0
        text='\n'.join(mod.analyse_flash(bytes(d),b'\xff'*0x93000))
        self.assertIn('Boot head differs',text)
        self.assertIn('0/143 firmware sectors differ',text)
    def test_installed_fw_different_is_warning(self):
        d=bytearray(self.data);d[0x4010]=0
        text='\n'.join(mod.analyse_flash(bytes(d),b'\xff'*0x93000))
        self.assertIn('1/143 firmware sectors differ',text)
        self.assertIn('do NOT treat this backup as confirmation',text)
    def test_no_backup_report_no_device_ops(self):
        text=mod.report(self.d,self.p,self.q,None)
        self.assertIn('WAITING FOR VERIFIED DOUBLE BACKUP',text)
        self.assertIn('FLASH WRITES STILL BLOCKED',text)
    def test_bad_fw_flash_geometry_stop(self):
        with self.assertRaisesRegex(ValueError,'not 0x93000'):mod.analyse_flash(self.data,b'a')
    def test_missing_only_one_refuses(self):
        self.p.write_bytes(self.data)
        with self.assertRaisesRegex(ValueError,'both read-only backup files'):mod.report(self.d,self.p,self.q,None)
if __name__=='__main__':unittest.main()
