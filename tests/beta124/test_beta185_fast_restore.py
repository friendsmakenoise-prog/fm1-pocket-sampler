"""B185 post-write audit scope tests with mocked hardware; real planner fixture."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch,Mock
from contextlib import ExitStack
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta185_selective_restore as fast
import test_beta130_restore_profile as fixture
from test_beta137_future_project_backup import valid_record

class Verification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.RestoreProfile.setUpClass()
    def setUp(self):
        self.f=fixture.RestoreProfile();self.f.setUp()
        self.addCleanup(self.f.doCleanups)
    def run_case(self,groups,full_audit,receipt_override=None):
        f=self.f
        import bboy_beta184_selective_restore as old
        plan=old.plan_sounds(f.snapshot,"Felucca",f.live,groups)
        rec,_=valid_record()
        p=fast.Prepared(plan,tuple(groups),rec,rec,f.root/"before.bboyproj",fast.sha(rec),False)
        expected=["Sample "+s for s in plan.changed_abc]
        if plan.change_dx7:expected.append("DX7 + Bass")
        expected.extend("Drum %02d"%k for k in plan.drum_keys)
        receipt={"result":"PROFILE_COMPONENTS_PHYSICALLY_READBACK_VERIFIED",
                 "completed":expected,"physical_writes":len(expected)}
        if receipt_override:receipt.update(receipt_override)
        with ExitStack() as stack:
            stack.enter_context(patch.object(fast,"runtime_gate"))
            stack.enter_context(patch.object(fast.full,"verify"))
            stack.enter_context(patch.object(fast.usb,"probe_identity",return_value=fast.IDENTITY))
            stack.enter_context(patch.object(fast.song_reader,"get_from_device",return_value=(rec,b"P"*32)))
            writer=stack.enter_context(patch.object(fast.engine,"execute",return_value=receipt))
            read=stack.enter_context(patch.object(fast.reader,"read_connected",return_value=f.target))
            check=stack.enter_context(patch.object(fast,"verify_final",return_value=True))
            if receipt_override:
                with self.assertRaisesRegex(ValueError,"receipt differs"):
                    fast.execute(p,fast.CONSENT,confirm=lambda:None,full_audit=full_audit)
                read.assert_not_called();return
            result=fast.execute(p,fast.CONSENT,confirm=lambda:None,full_audit=full_audit)
            writer.assert_called_once()
            want=full_audit or bool(plan.drum_plans)
            self.assertEqual(read.call_count,int(want))
            self.assertEqual(check.call_count,int(want))
            self.assertEqual(result["all_sound_components_readback_verified"],want)
            self.assertTrue(result["changed_components_writer_readback_verified"])
            self.assertEqual(result["completed"],expected)
    def test_standard(self):self.run_case(["sample_A"],False)
    def test_full(self):self.run_case(["sample_A"],True)
    def test_drums_force_full(self):self.run_case(["drums"],False)
    def test_wrong_receipt_stops(self):self.run_case(["sample_A"],False,{"completed":["Sample B"]})

if __name__=="__main__":unittest.main()
