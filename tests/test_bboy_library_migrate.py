import sys,tempfile,unittest,zipfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import bboy_library_migrate as lib
class Migration(unittest.TestCase):
    def test_copy_keeps_originals_and_bundles(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"Old";src.mkdir();p=src/"profile";p.mkdir()
            (p/"A.ulaw").write_bytes(b"audio");(p/"manifest.json").write_text("{}")
            (src/"copy.ulaw").write_bytes(b"audio")
            with zipfile.ZipFile(src/"Beat.bboyproj","w") as z:z.writestr("manifest.json",json.dumps({"format":"BBOY_PROJECT_V2"}))
            (src/"Copy.bboyproj").write_bytes((src/"Beat.bboyproj").read_bytes())
            dest=root/"Library";plan=lib.scan([src],dest)
            self.assertFalse(dest.exists());self.assertEqual(len(plan["duplicates"]),2)
            lib.migrate(plan)
            self.assertEqual(len(list((dest/"Projects").glob("*.bboyproj"))),1)
            self.assertEqual((dest/"Legacy Imports/01 - Old/profile/A.ulaw").read_bytes(),b"audio")
            self.assertTrue((p/"manifest.json").exists())
            with self.assertRaises(FileExistsError):lib.migrate(plan)
    def test_changed_source_stops(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"Old";src.mkdir();p=src/"x";p.write_bytes(b"one")
            dest=root/"Library";plan=lib.scan([src],dest);p.write_bytes(b"two")
            with self.assertRaises(ValueError):lib.migrate(plan)
            self.assertFalse(dest.exists())
    def test_overlap_and_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/"Old";src.mkdir();(src/"link").symlink_to(root)
            with self.assertRaises(ValueError):lib.scan([src],src/"Library")
            self.assertEqual(len(lib.scan([src],root/"Library")["skipped"]),1)
if __name__=="__main__":unittest.main()
