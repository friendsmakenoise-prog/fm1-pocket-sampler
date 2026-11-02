"""Read-only NOR attachment, fixed FM808 transform and no-authority gates."""
import hashlib,pathlib,shutil,subprocess,tempfile,unittest,struct,zlib,json,re
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SCRIPT=ROOT/'scripts/stagebk11h_nor_reader_integration.py'
PROJECT=ROOT/'hardware/ac791n/project'
C=PROJECT/'bk11h_nor_bank.c'
H=PROJECT/'bk11h_nor_bank.h'
BANK=ROOT/'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin'
VCED=ROOT/'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_Decoded_7750.bin'

def image():
    # Host-only test image with valid unique 50-slot mapping.
    ids=bytes(range(50))+b'\xff'*78
    packed=b''.join(bytes((i*7+j*3)&255 for j in range(128)) for i in range(50))
    hd=bytearray(64);hd[:4]=b'BK11'
    struct.pack_into('<IIIIII',hd,4,1,50,128,6400,zlib.crc32(ids)&0xffffffff,zlib.crc32(packed)&0xffffffff)
    hd[28:60]=hashlib.sha256(ids+packed).digest()
    struct.pack_into('<I',hd,60,zlib.crc32(hd[:60])&0xffffffff)
    return bytes(hd)+ids+packed+b'\xff'*(8192-6592)
class BK11H(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:raise unittest.SkipTest('Host compiler not available')
        cls.tmp=tempfile.TemporaryDirectory(prefix='bk11h_')
        cls.exe=pathlib.Path(cls.tmp.name)/'nor_test'
        cls.fixture=pathlib.Path(cls.tmp.name)/'bank.bin'
        cls.fixture.write_bytes(image())
        run=subprocess.run([cc,'-std=c11','-DBK11H_HOST_ONLY_MOCK=1','-O2','-Wall','-Wextra','-Werror',
            '-I',str(PROJECT),str(PROJECT/'bk11b_bank.c'),str(C),
            str(HERE/'nor_cli.c'),'-o',str(cls.exe)],text=True,capture_output=True)
        if run.returncode:raise RuntimeError(run.stderr)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def go(self,mode='valid',path=None):
        return subprocess.run([str(self.exe),str(path or self.fixture),mode],capture_output=True)
    def test_valid_mock_nor_image_50_native_voices(self):
        r=self.go();self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(len(r.stdout),7750)
    def test_no_certification_fail_closed(self):self.assertNotEqual(self.go('unapproved').returncode,0)
    def test_known_sample_region_rejected(self):self.assertNotEqual(self.go('sample').returncode,0)
    def test_all_known_vendor_regions_fail_closed(self):
        for mode in ('sample','fm6','userpreset','vm','autosave','usr4'):
            with self.subTest(mode=mode):
                self.assertNotEqual(self.go(mode).returncode,0)
    def test_raw_xip_disagree_rejected(self):self.assertNotEqual(self.go('rawdiff').returncode,0)
    def test_tampered_image_rejected(self):self.assertNotEqual(self.go('badmap').returncode,0)
    def test_truncated_region_rejected(self):self.assertNotEqual(self.go('trunc').returncode,0)
    def test_no_raw_reader_rejected(self):self.assertNotEqual(self.go('noraw').returncode,0)
    def test_real_fm808_bank_50_native_vced(self):
        if not(BANK.is_file() and VCED.is_file()):self.skipTest('BK11 bank absent in test checkout')
        r=self.go(path=BANK)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(r.stdout,VCED.read_bytes())
    def test_real_custom_5_syx_bank_native_50_voices(self):
        custom=ROOT/'hardware/ac791n/build/stagebk11e_dx7_sysex_import/BK11E_DX7_5bb26f2e8ef1_OFFLINE_DO_NOT_FLASH.bin'
        if not custom.is_file():self.skipTest('BK11E custom bank not present in test checkout')
        self.assertEqual(hashlib.sha256(custom.read_bytes()).hexdigest(),
                         '5bb26f2e8ef14880e20a0728cad175c8e0843e12ca2aabb8279ede889f6c8ce2')
        result=self.go(path=custom)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(result.stdout),7750)
        self.assertEqual(hashlib.sha256(result.stdout).hexdigest(),
                         '0d7ee5640a7b2442058f149a6355dd04c772d2910b04bf8b6a69abbf974ce21a')
    def test_production_gate_no_addresses_or_writes(self):
        src=C.read_text();script=SCRIPT.read_text()
        self.assertIn('#define BK11H_PHYSICAL_BANK_BASE 0u',src)
        self.assertIn('#define BK11H_STORAGE_OWNERSHIP_APPROVED 0u',src)
        self.assertNotIn('FM1_XIP(',src)
        for forbidden in ('fl_erase','fl_write','fl_prog'):
            self.assertNotIn(forbidden,src)
        self.assertIn('bk11h_prepare_before_audio();',script)
        self.assertIn('bk11h_decode_voice((unsigned)idx+1u,v)',script)
        self.assertNotIn('BK11D_ROM_BANK_TEST_IMAGE',script)
    def test_source_transform_synthetic_and_voice_labels(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('bk11h_transform',SCRIPT)
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        synthetic='\n'.join([
            '#include "stagebk9_nor_abc_playback.c"',
            '#include "stagebi_provisioner_service.c"',
            '#include "stagebe_bbu_flash_adapter.c"',
            '#define BB54_COMPACT_COUNT 50u',
            '_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");',
            '    b=BB54_PACKED[bb54_slot_for_index(idx)];',
            '    for(op=0u;op<6u;op++){',
            '    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];',
            '    /* Human-friendly 001..128 label',
            'bb54_label[i+4u]=(char)((b[118u+i]>=97u && b[118u+i]<=122u)?(b[118u+i]-32u):b[118u+i]);',
            'bk9_check_slots_before_audio();',
            '    bb_audio_init();'])
        out=mod.transform(synthetic)
        self.assertIn('bk11h_decode_voice((unsigned)idx+1u,v)',out)
        self.assertIn('bk11h_prepare_before_audio();',out)
        self.assertIn('v[145u+i]>=97u',out)
        self.assertNotIn('b[118u+i]>=97u',out)
        self.assertIn('#include "stagebe_bbu_flash_adapter.c"',out)
        self.assertEqual(out.count(mod.MARKER),1)
    def test_exact_fm808_source_guard_and_one_startup(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('bk11h_script',SCRIPT)
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        srcfile=ROOT/mod.SOURCE_REL
        if not srcfile.is_file():self.skipTest('Pinned real FM808 source is absent')
        src=mod.validate_inputs(ROOT)
        rewritten=mod.transform(src)
        self.assertEqual(rewritten.count('bk11h_prepare_before_audio();'),1)
        self.assertEqual(rewritten.count('bk11h_decode_voice('),1)
        self.assertEqual(rewritten.count('bk9_check_slots_before_audio();'),1)
        self.assertEqual(rewritten.count('#include "stagebe_bbu_flash_adapter.c"'),1)
if __name__=='__main__':unittest.main()
