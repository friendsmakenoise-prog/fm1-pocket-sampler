from pathlib import Path
import subprocess,tempfile,unittest,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta197_packed_drum_native_review as b
class PackedDrums(unittest.TestCase):
    def test_core(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"test"
            subprocess.run(["cc","-std=c99","-O2","-I",str(ROOT/"hardware/ac791n/project"),str(ROOT/"tests/beta124/beta197_packed_drum_test.c"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
    def test_dispatch(self):
        src="\n".join((b.parent.EXTRA,b.parent.NEXT,b.parent.OTA_GUARD))
        out=b.transform(src)
        self.assertIn("b197_usb_service() || b195_usb_service()",out)
        self.assertIn("if (b195_live.active || b197_live.active) return;",out)
        with self.assertRaises(Exception):b.transform(out)
if __name__=="__main__":unittest.main()
