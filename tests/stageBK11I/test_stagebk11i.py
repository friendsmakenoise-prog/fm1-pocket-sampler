"""BK11I: NOR swap in host simulator only. No MIDI, updater or FM-1 address."""
from pathlib import Path
import hashlib,subprocess,shutil,tempfile,unittest,struct,zlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
P=ROOT/'hardware/ac791n/project'

def bank():
    ids=bytes(range(50))+bytes([255])*78
    voice=bytes((i*11+j*7)&255 for i in range(50) for j in range(128))
    h=bytearray(64);h[:4]=b'BK11'
    struct.pack_into('<IIIIII',h,4,1,50,128,6400,zlib.crc32(ids)&0xffffffff,zlib.crc32(voice)&0xffffffff)
    h[28:60]=hashlib.sha256(ids+voice).digest()
    struct.pack_into('<I',h,60,zlib.crc32(h[:60])&0xffffffff)
    return bytes(h)+ids+voice+bytes([255])*(8192-6592)

class Provisioning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc=shutil.which('cc') or shutil.which('clang')
        if cc is None:raise unittest.SkipTest('C compiler missing')
        cls.tmp=tempfile.TemporaryDirectory(prefix='bk11i_')
        cls.valid=Path(cls.tmp.name)/'valid.bin';cls.valid.write_bytes(bank())
        cls.broken=Path(cls.tmp.name)/'bad.bin'
        b=bytearray(bank());b[500]^=0x55;cls.broken.write_bytes(b)
        for mode,opts in [('host',['-DBK11I_HOST_SIMULATION=1']),('prod',[])]:
            cmd=[cc,'-std=c11','-O2','-Wall','-Wextra','-Wno-unused-function','-Werror',*opts,
                '-I',str(P),str(P/'bk11b_bank.c'),str(P/'bk11i_bank_write.c'),
                str(HERE/'bk11i_sim.c'),'-o',str(Path(cls.tmp.name)/mode)]
            cp=subprocess.run(cmd,text=True,capture_output=True)
            if cp.returncode:raise RuntimeError(cp.stderr)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def run_sim(self,mode='valid',path=None,prod=False):
        exe=Path(self.tmp.name)/('prod' if prod else 'host')
        return subprocess.run([str(exe),str(path or self.valid),mode],capture_output=True)
    def test_complete_8192_byte_swap(self):self.assertEqual(self.run_sim().returncode,0)
    def test_interrupted_upload_never_accepts_partial_bank(self):self.assertEqual(self.run_sim('interrupt').returncode,0)
    def test_failed_program_stops(self):self.assertEqual(self.run_sim('writefail').returncode,0)
    def test_raw_xip_disagreement_stops(self):self.assertEqual(self.run_sim('rawdiff').returncode,0)
    def test_uncertified_rejected_without_erase(self):self.assertEqual(self.run_sim('nopermission').returncode,0)
    def test_real_sloop_address_rejected_without_erase(self):self.assertEqual(self.run_sim('badaddress').returncode,0)
    def test_corrupt_bank_never_passes_validation(self):self.assertNotEqual(self.run_sim(path=self.broken).returncode,0)
    def test_production_binary_never_erases(self):self.assertEqual(self.run_sim(prod=True).returncode,0)
    def test_production_source_lock(self):
        c=(P/'bk11i_bank_write.c').read_text()
        self.assertIn('#if !defined(BK11I_HOST_SIMULATION) || BK11I_HOST_SIMULATION != 1',c)
        self.assertIn('return BK11I_LOCKED;',c)
        self.assertIn('f->base!=0x30000000u',c)
        assert '0xDC000' not in c
    def test_existing_nor_gate_is_explicit_allowlist_only(self):
        c=(P/'bk11h_nor_bank.c').read_text()
        self.assertIn('BK11H_HOST_ONLY_MOCK',c)
        self.assertIn('return 0;',c.split('#else',1)[1].split('#endif',1)[0])
        self.assertNotIn('base<0xE5000u',c)
    def test_real_verified_custom_image_if_available(self):
        p=ROOT/'hardware/ac791n/build/stagebk11e_dx7_sysex_import/BK11E_DX7_5bb26f2e8ef1_OFFLINE_DO_NOT_FLASH.bin'
        if not p.is_file():self.skipTest('Mac custom bank not in this checkout')
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),
                         '5bb26f2e8ef14880e20a0728cad175c8e0843e12ca2aabb8279ede889f6c8ce2')
        self.assertEqual(self.run_sim(path=p).returncode,0)
if __name__=='__main__':unittest.main()
