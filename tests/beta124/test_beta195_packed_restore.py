from pathlib import Path
import subprocess,tempfile,unittest,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta195_packed_restore_native_review as build
class PackedRestore(unittest.TestCase):
    def test_c_transaction(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"test"
            subprocess.run(["cc","-std=c99","-O2","-I",str(ROOT/"hardware/ac791n/project"),str(ROOT/"tests/beta124/beta195_packed_restore_test.c"),"-o",str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
    def test_transform_dispatch_before_legacy(self):
        source="\n".join((build.OLD,build.b187.EXTRA,build.DISPATCH,build.OTA_ANCHOR))
        updated=build.transform(source)
        self.assertIn(build.NEW,updated)
        self.assertIn("if (!(b195_usb_service() || b186_bank_usb_review()",updated)
        self.assertIn("if (b195_live.active) return;",updated)
        with self.assertRaises(Exception):build.transform(updated)
if __name__=="__main__":unittest.main()
