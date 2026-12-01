from pathlib import Path
import sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta198_fm825_packed_drum_package as b
class ExactDrumPackage(unittest.TestCase):
    def test_reject_unreviewed_zip(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"not-reviewed.zip";p.write_bytes(b"wrong")
            with self.assertRaises(RuntimeError):b.native(p)
    def test_identity_and_pins(self):
        self.assertEqual(b.IDENTITY,"FM-1_825")
        self.assertEqual(len(b.PIN),12)
        self.assertNotEqual(b.PARENT_SHA,b.prev.PARENT_SHA)
if __name__=="__main__":unittest.main()
