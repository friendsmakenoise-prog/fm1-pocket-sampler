"""BK11B host-only read-only image/XIP-reader parity and corruption tests."""
import hashlib,os,pathlib,shutil,struct,subprocess,tempfile,unittest,zlib,json
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SRC=ROOT/'hardware/ac791n/project/bk11b_bank.c'
HDR=ROOT/'hardware/ac791n/project/bk11b_bank.h'
CLI=HERE/'bk11b_cli.c'
BK11=ROOT/'hardware/ac791n/build/stagebk11_dx7_offline'
def sha(x):return hashlib.sha256(x).hexdigest()
def image(ids,bank):
    hdr=bytearray(64)
    hdr[:4]=b'BK11'
    struct.pack_into('<IIIIII',hdr,4,1,50,128,6400,zlib.crc32(ids)&0xffffffff,zlib.crc32(bank)&0xffffffff)
    hdr[28:60]=hashlib.sha256(ids+bank).digest()
    struct.pack_into('<I',hdr,60,zlib.crc32(hdr[:60])&0xffffffff)
    return bytes(hdr)+ids+bank+b'\xff'*(8192-6592)
def python_decode(b):
    out=bytearray(155)
    for op in range(6):
        p,u=op*17,op*21
        out[u:u+11]=b[p:p+11]
        out[u+11]=b[p+11]&3;out[u+12]=(b[p+11]>>2)&3
        out[u+13]=b[p+12]&7;out[u+14]=b[p+13]&3
        out[u+15]=(b[p+13]>>2)&7;out[u+16]=b[p+14]
        out[u+17]=b[p+15]&1;out[u+18]=(b[p+15]>>1)&31
        out[u+19]=b[p+16];out[u+20]=(b[p+12]>>3)&15
    out[126:135]=b[102:111]
    out[135]=b[111]&7;out[136]=(b[111]>>3)&1
    out[137:141]=b[112:116]
    out[141]=b[116]&1;out[142]=(b[116]>>1)&7
    out[143]=(b[116]>>4)&7;out[144]=b[117]
    out[145:155]=b[118:128]
    return bytes(out)
class BK11B(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc=shutil.which('cc')
        if not cc: raise unittest.SkipTest('C compiler unavailable')
        cls.tmp=tempfile.TemporaryDirectory(prefix='bk11b_')
        cls.exe=pathlib.Path(cls.tmp.name)/'decode'
        p=subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror',
            '-I',str(HDR.parent),str(SRC),str(CLI),'-o',str(cls.exe)],capture_output=True,text=True)
        if p.returncode:raise RuntimeError(p.stderr)
        cls.ids=bytes(list(range(50))+[255]*78)
        cls.bank=b''.join(bytes((i*13+j*5)%256 for j in range(128)) for i in range(50))
        cls.data=image(cls.ids,cls.bank)
        cls.expected=b''.join(python_decode(cls.bank[i:i+128]) for i in range(0,6400,128))
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def run_image(self,data):
        f=pathlib.Path(self.tmp.name)/'fixture.bin';f.write_bytes(data)
        return subprocess.run([str(self.exe),str(f)],capture_output=True)
    def test_synthetic_all_50_native_decode_equal_python(self):
        p=self.run_image(self.data)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(p.stdout,self.expected)
    def test_corrupt_payload_rejected(self):
        f=bytearray(self.data);f[200]^=1
        self.assertNotEqual(self.run_image(f).returncode,0)
    def test_corrupt_header_rejected(self):
        f=bytearray(self.data);f[8]^=1
        self.assertNotEqual(self.run_image(f).returncode,0)
    def test_corrected_checksums_still_reject_duplicate_map(self):
        ids=bytearray(self.ids);ids[1]=0
        self.assertNotEqual(self.run_image(image(bytes(ids),self.bank)).returncode,0)
    def test_truncated_image_rejected(self):
        self.assertNotEqual(self.run_image(self.data[:-1]).returncode,0)
    def test_padding_not_ff_rejected(self):
        f=bytearray(self.data);f[-1]=0
        self.assertNotEqual(self.run_image(f).returncode,0)
    def test_sha_mismatch_rejected_even_with_header_crc_repaired(self):
        f=bytearray(self.data);f[28]^=1
        struct.pack_into('<I',f,60,zlib.crc32(f[:60])&0xffffffff)
        self.assertNotEqual(self.run_image(f).returncode,0)
    def test_real_fm808_bank_against_previous_bk11_report(self):
        im=BK11/'BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin'
        vd=BK11/'BK11_Lean50_Decoded_7750.bin'
        rp=BK11/'BK11_Offline_Proof_Report.json'
        if not (im.is_file() and vd.is_file() and rp.is_file()):
            self.skipTest('Real BK11 source outputs not present; synthetic tests still apply')
        report=json.loads(rp.read_text())
        self.assertEqual(sha(im.read_bytes()),report['image_sha256'])
        self.assertEqual(sha(vd.read_bytes()),report['native_decode_parity']['vced_sha256'])
        p=self.run_image(im.read_bytes())
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(p.stdout,vd.read_bytes())
        self.assertEqual(len(p.stdout),7750)
if __name__=='__main__':unittest.main()
