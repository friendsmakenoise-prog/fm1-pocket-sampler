"""B184 pure planning and inherited writer execution using real synthetic CRC geometry."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from test_beta137_future_project_backup import valid_record
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta184_selective_restore as selected
import test_beta130_restore_profile as fixture

class SelectiveRestore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.RestoreProfile.setUpClass()
    def setUp(self):
        self.f=fixture.RestoreProfile()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
    def test_keep_drums_and_dx7_even_if_different(self):
        f=self.f
        with patch.object(selected.engine.current,"discover_firmware",side_effect=AssertionError("must not plan unchecked drums")):
            plan=selected.plan_sounds(f.snapshot,"Felucca",f.live,["song","sample_A","sample_B"])
        self.assertEqual(plan.changed_abc,("A",))
        self.assertFalse(plan.change_dx7)
        self.assertEqual(plan.drum_keys,())
        selected.verify_scope(plan,["song","sample_A","sample_B"])
        with self.assertRaises(ValueError):selected.verify_scope(plan,["song"])
        calls=[]
        def send(slot,path,port,*args,**kwargs):
            calls.append(slot);kwargs["begin_confirm"]()
            return {"slot":slot,"sha256":selected.sha(path.read_bytes()),"readback_verified":True}
        def wrong(*a,**k):raise AssertionError("unchecked writer invoked")
        receipt=selected.engine.execute(plan,selected.engine.PHRASE,
            confirm=lambda:None,sample_sender=send,dx_sender=wrong,drum_sender=wrong)
        self.assertEqual(calls,["A"])
        self.assertEqual(receipt["completed"],["Sample A"])
        final=dict(f.live,samples={**f.live["samples"],"A":f.target["samples"]["A"]})
        self.assertTrue(selected.verify_final(plan,final))
        with self.assertRaisesRegex(ValueError,"drum bank differs"):
            selected.verify_final(plan,dict(final,drums=f.target["drums"]))
    def test_drums_only_and_unchanged_banks(self):
        f=self.f
        plan=selected.plan_sounds(f.snapshot,"Felucca",f.live,["drums"])
        self.assertEqual(plan.drum_keys,(2,9))
        self.assertEqual(plan.changed_abc,())
        self.assertFalse(plan.change_dx7)
        final=dict(f.live,drums=plan.drum_plans[-1].new_bank)
        self.assertTrue(selected.verify_final(plan,final))
        plan=selected.plan_sounds(f.snapshot,"Felucca",f.target,["song","sample_A","drums","dx7_bass"])
        self.assertFalse(plan.has_changes)
    def test_song_only_no_sound_writer_and_backup_pinned(self):
        record,_=valid_record()
        with TemporaryDirectory() as td:
            root=Path(td)
            p=selected.PreparedSong("Felucca",record,record,root/"before.bboyproj",
                   selected.sha(record),selected.sha(record))
            selected.full.legacy.save_file(p.backup_path,record)
            with patch.object(selected,"runtime_gate"), \
                 patch.object(selected.usb,"probe_identity",return_value="FM-1_821"), \
                 patch.object(selected.song_reader,"get_from_device",return_value=(record,b"P"*32)), \
                 patch.object(selected.ram,"send_to_device") as sender, \
                 patch.object(selected.engine,"execute") as sound_sender:
                self.assertEqual(selected.execute_song_only(p,selected.CONSENT)["status"],"ALREADY_MATCHES")
                sender.assert_not_called();sound_sender.assert_not_called()
                with self.assertRaises(ValueError):selected.execute_song_only(p,"wrong")
                p.backup_path.write_bytes(b"not an archive")
                with self.assertRaises(Exception):selected.execute_song_only(p,selected.CONSENT)
                sender.assert_not_called();sound_sender.assert_not_called()

    def test_source_change_after_planning_refused(self):
        f=self.f
        p=selected.plan_sounds(f.snapshot,"Felucca",f.live,["sample_A"])
        (f.snapshot/"A.ulaw").write_bytes(b"x"*76800)
        with self.assertRaises(Exception):selected.verify_final(p,f.live)

    def test_invalid_selection_and_runtime(self):
        for bad in ([],["drums","drums"],["firmware"],["sample_D"]):
            with self.assertRaises(ValueError):selected.selection(bad)
        with self.assertRaisesRegex(ValueError,"installed FM821"):selected.runtime_gate()

if __name__=="__main__":unittest.main()
