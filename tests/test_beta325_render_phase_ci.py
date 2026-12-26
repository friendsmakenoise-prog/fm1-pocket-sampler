"""B325 source-only gate tests. No SDK, firmware, USB, or device dependency."""
from __future__ import annotations
import hashlib
import sys
import unittest
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta325_render_phase_source_gate as b325

class B325Phase(unittest.TestCase):
    def test_exact_source_pins_and_nonapproval_boundary(self):
        self.assertEqual(b325.ZIP_SHA,
          "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32")
        self.assertEqual(b325.MAIN_SHA,
          "87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98")
        s=(ROOT/"scripts/beta325_render_phase_source_gate.py").read_text()
        for word in ("b250_render(active251,v250,o250)",
                     "bb212_work[0]+=now-stamp",
                     "bb212_work[1]+=now-stamp",
                     "bb212_work[2]+=fm1_ticks()-stamp",
                     "s=bb_sample_mix_one(s);","s=bb_chop_mix_one(s);",
                     "result=link->join(link->ctx,&digest);",
                     "v.next_voice_wcet_ticks=0u;",
                     "hardware_timing_calibrated=False",
                     "flash_approved=False","device_access=False"):
            self.assertIn(word,s)
        self.assertNotIn(".fwsc",s)
    def test_exact_owner_native_if_local(self):
        paths=[ROOT/"hardware/ac791n/build"/b325.ORIGINAL,
               Path.home()/"Downloads"/b325.ORIGINAL,
               Path("/mnt/data")/b325.ORIGINAL]
        files=[p for p in paths if p.is_file() and
               hashlib.sha256(p.read_bytes()).hexdigest()==b325.ZIP_SHA]
        if not files:
            self.skipTest("SHA-pinned owner archive not present in generic CI")
        with zipfile.ZipFile(files[0]) as z:
            inputs=[z.read(n) for n in
                    ("main_b300.c","b250_render.h","b251_transport.c","bboy_msfa_core.h")]
        result=b325.phase(*inputs)
        self.assertEqual(result["blocks_per_half"],4)
        self.assertEqual(result["nominal_half_us_integer"],5804)
        self.assertTrue(result["ops_includes_CPU1_join_if_active"])
        self.assertTrue(result["mix_includes_post_join_sample_C_and_FX"])
        self.assertFalse(result["new_adaptive_cpu0_voice_enabled"])
        changed=inputs.copy()
        changed[1]=changed[1].replace(b"b250_voice(v[0],o[0]);",
                                       b"b250_voice(v[5],o[5]);",1)
        with self.assertRaisesRegex(ValueError,"CPU0 join ordering"):
            b325.phase(*changed)
        changed=inputs.copy()
        changed[0]=changed[0].replace(b"s=bb_chop_mix_one(s);",
                                      b"s=bb_chop_mix_one_alt(s);",1)
        with self.assertRaisesRegex(ValueError,"main C source SHA"):
            b325.phase(*changed)

if __name__=="__main__":unittest.main()
