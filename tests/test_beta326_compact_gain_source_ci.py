"""B326 source-only and exact owner tri-archive adapter guards.

Generic CI has no owner ZIPs and must not claim native/emulator or FWSC PASS.
Full source-only validation runs only where the three accepted ZIPs exist.
"""
from __future__ import annotations
import hashlib
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta326_gain_b317_compact_native_preflight_review as b326

class B326Integration(unittest.TestCase):
    def test_source_pins_and_hard_boundary(self):
        self.assertEqual(b326.B323_SHA,
             "9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264")
        self.assertEqual(b326.B317_SHA,
             "ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5")
        self.assertEqual(b326.B323_PARENT_SHA,
             "06e77381ed171827afc81a6c0bc0eb59cadb8416110ab6c186a51431c594dafd")
        self.assertEqual(b326.B323_MAIN_SHA,
             "db30f000ce11fee34fac2079a7bc1a871f01d348735ac65085ec55315d5db476")
        self.assertEqual(b326.B317_COMPACT_APP_SHA,
             "67729a30b2313c0401e0e22cc3a1a7cc8f342034ab891f7cf5d9a268e36502f2")
        self.assertEqual(b326.MAX_EXISTING_FM857_EXE,185180)
        self.assertEqual(b326.B317_ORIGINAL_COMPACT_BYTES,185128)
        self.assertEqual(b326.OPTIMIZE,"-Oz")
        self.assertEqual(b326.B317_VARIANT,"oz_hex_directfmus_launch")
        self.assertTrue(b326.OUTPUT.endswith("REVIEW_ONLY.zip"))
        self.assertNotIn(".fwsc",b326.OUTPUT)
        s=(ROOT/"scripts/beta326_gain_b317_compact_native_preflight_review.py").read_text()
        for marker in ("b317.display_transform",
                       "b314.native_overlay(stage,proxy,state[\"newsy\"]",
                       "b314.emulator(stage,proxy",
                       "b308.compare(ref,new)",
                       "b314.b307.prior.op_call(pc,dest)",
                       "len(app)<=MAX_EXISTING_FM857_EXE",
                       "cpu1","firmware_generated=False",
                       "flash_approved=False",
                       "adaptive_second_voice_enabled=False",
                       "restored_old_to_new_original_fmus_calls"):
            if marker=="cpu1":
                self.assertIn("CPU1",s)
            else:self.assertIn(marker,s)

    def test_safe_relative_call_and_function_diff(self):
        self.assertEqual(b326.MAIN_GAIN32,
            b"    if(bb53_mute[channel])return 0;\n"
            b"    int32_t level=(int32_t)bb53_level[channel];\n"
            b"    return (input*level)/100;")
        self.assertEqual(b326.MAIN_ORIG_GAIN,
            b"    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);")
        expected=(32768*131068+511)//512*255
        self.assertEqual(expected,2139029760)
        self.assertLess(expected,(1<<31)-1)

    def test_actual_three_owner_archives_projections_when_available(self):
        origins=[ROOT/"hardware/ac791n/build",Path.home()/"Downloads",Path("/mnt/data")]
        items=[]
        for name,expected in ((b326.B313_NAME,b326.B313_SHA),
                              (b326.B323_NAME,b326.B323_SHA),
                              (b326.B317_NAME,b326.B317_SHA)):
            found=[base/name for base in origins if (base/name).is_file() and
                hashlib.sha256((base/name).read_bytes()).hexdigest()==expected]
            if not found:self.skipTest("one or more SHA-pinned owner archives absent in generic CI")
            items.append(found[0])
        with b326.safezip(items[0]) as z313, b326.safezip(items[1]) as z323, \
                b326.safezip(items[2]) as z317:
            state=b326.match_receipts(z313,z323,z317)
            adapter,moved=b326.projection(z313,z323,state)
            self.assertEqual(len(state["newhooks"]),9)
            self.assertEqual(moved,12)
            self.assertEqual(adapter.read(b326.B323_PARENT_NAME),
                             z323.read(b326.B323_PARENT_NAME))
            self.assertNotEqual(adapter.read("auto_overlay.ld"),z313.read("auto_overlay.ld"))
            a=json.loads(adapter.read("receipt.json"))
            self.assertEqual(a["b323_chosen_variant"],"signed32")
            self.assertEqual(sum(x["replacement"]=="bb903_text"
                                 for x in state["b317hooks"]),2)
            self.assertEqual(len(state["b323_parent"]),182360)
            class CorruptParent:
                def read(self,name):
                    data=z323.read(name)
                    if name==b326.B323_PARENT_NAME:
                        data=data[:-1]+bytes((data[-1]^1,))
                    return data
            with self.assertRaisesRegex(ValueError,"parent source or size changed"):
                b326.match_receipts(z313,CorruptParent(),z317)

if __name__=="__main__":unittest.main()
