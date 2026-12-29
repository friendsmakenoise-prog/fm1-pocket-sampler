"""B330 pure source transformation, exact owner ZIP when available."""
from __future__ import annotations
import hashlib,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta330_join_wait_timer_source_review as b330
class B330Source(unittest.TestCase):
    def test_two_relocations_only_and_no_new_RAM_state(self):
        self.assertEqual(b330.B313_SHA,
          "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32")
        self.assertEqual(b330.B326_SHA,
          "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec")
        self.assertEqual(b330.NEW_JOIN.count("b313_voice_begin();"),1)
        self.assertEqual(b330.NEW_JOIN.count("b313_voice_end();"),1)
        self.assertEqual(b330.NEW_JOIN.count("result=link->join"),1)
        self.assertIn("b250_voice(v[0],o[0]);",b330.NEW_VOICE)
        self.assertEqual(len(b330.NEW_LABEL),len(b330.OLD_LABEL))
        self.assertNotIn(".fwsc",b330.OUTPUT)
        s=(ROOT/"scripts/beta330_join_wait_timer_source_review.py").read_text()
        self.assertIn("firmware_generated=False,flash_approved=False,device_access=False",s)
        self.assertIn("t.replace(NEW_JOIN,OLD_JOIN",s)
    def test_reject_nonoriginal_or_incomplete_source(self):
        with self.assertRaisesRegex(ValueError,"SHA drift"):
            b330.patch_header(b"static void unknown(){}")
        with self.assertRaisesRegex(ValueError,"SHA drift"):
            b330.patch_overlay(b"abc")
    def test_authentic_B313_B326_source_if_available(self):
        locations=[ROOT/"hardware/ac791n/build",Path.home()/"Downloads",Path("/mnt/data")]
        pairs=[]
        for name,digest in ((b330.B313_NAME,b330.B313_SHA),(b330.B326_NAME,b330.B326_SHA)):
            matched=[base/name for base in locations if (base/name).is_file() and
                     hashlib.sha256((base/name).read_bytes()).hexdigest()==digest]
            if not matched:self.skipTest("exact owner source ZIP not available in CI")
            pairs.append(matched[0])
        import zipfile
        with zipfile.ZipFile(pairs[0]) as orig,zipfile.ZipFile(pairs[1]) as integ:
            h=orig.read("b250_render.h");o=integ.read("b265_live.c")
        hh=b330.patch_header(h);oo=b330.patch_overlay(o)
        self.assertIn(b"b313_voice_begin();\n        result=link->join",hh)
        self.assertIn(b'current==B265_ON?"J0HX"',oo)
        self.assertEqual(hh.count(b"result=link->join"),1)
        self.assertEqual(oo.count(b"b251_start_review()"),1)
if __name__=="__main__":unittest.main()
