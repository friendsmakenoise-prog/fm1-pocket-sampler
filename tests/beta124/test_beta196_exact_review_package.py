from pathlib import Path
import sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta196_fm824_packed_transfer_package as b
class ExactReview(unittest.TestCase):
    def test_reject_modified_native_artifact(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"app.bin";f.write_bytes(b"not reviewed")
            with self.assertRaises(RuntimeError):b.pinned(f,b.APP_SHA)
    def test_distinct_rollback_and_candidate(self):
        self.assertEqual(b.PARENT_SHA,"5f35628cb9e4c2a694b0a1420890f7c439954475a498d1b59ae50cec67f009f6")
        self.assertNotEqual(b.IDENTITY,b.parent.IDENTITY)
        self.assertEqual(len(b.DIS_PIN),9)
if __name__=="__main__":unittest.main()
