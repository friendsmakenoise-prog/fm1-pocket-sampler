"""B329 linked native CPU1 activation path: fail closed and never flash."""
from __future__ import annotations
import hashlib,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta329_cpu1_linked_activation_source_gate as b329
class B329StartupLink(unittest.TestCase):
    def test_hardcoded_native_PI32_relative_call_encoding(self):
        self.assertEqual(b329.call(b329.START_PC,b329.START_DEST).hex(),"bfead28b")
        self.assertEqual((b329.START_PC,b329.START_DEST),
            (0x0202cf7a,0x0201e722))
        self.assertEqual(len(b329.SITES),4)
        for name,(src,pc,dest) in b329.SITES.items():
            self.assertEqual(len(b329.call(pc,dest)),4)
        with self.assertRaisesRegex(ValueError,"out-of-range"):
            b329.call(0,1<<30)
        with self.assertRaisesRegex(ValueError,"unaligned"):
            b329.call(100,105)
    def test_exact_archive_and_instrumentation_nonapproval_pins(self):
        self.assertEqual(b329.ZIP_SHA,
            "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec")
        self.assertEqual(b329.NATIVE_APP_SHA,
            "e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f")
        s=(ROOT/"scripts/beta329_cpu1_linked_activation_source_gate.py").read_text()
        for term in ("b265_poll","b265_prepare","b265_flash_quiet",
                     "b265_audio_quiet","quiet_music()","b251_start_review()",
                     "current==B265_ON","native CPU1",
                     "device_access"):
            if term=="native CPU1":
                self.assertIn("startup",s)
            else:self.assertIn(term,s)
        self.assertNotIn(".fwsc",b329.INPUT)
    def test_actual_owner_B326_when_present(self):
        places=[ROOT/"hardware/ac791n/build"/b329.INPUT,
                Path.home()/"Downloads"/b329.INPUT,Path("/mnt/data")/b329.INPUT]
        located=[p for p in places if p.is_file() and
                 hashlib.sha256(p.read_bytes()).hexdigest()==b329.ZIP_SHA]
        if not located:self.skipTest("exact B326 owner native ZIP absent on public CI")
        r=b329.audit(located[0])
        self.assertTrue(r["startup_reachable_via_b265_poll_musical_action"])
        self.assertFalse(r["physical_FM857_CPU1_active_proven"])
        self.assertFalse(r["flash_approved"])
if __name__=="__main__":unittest.main()
