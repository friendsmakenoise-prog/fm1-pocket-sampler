"""Reference pool geometry and planning export — no physical free-space claims."""
import json
from pathlib import Path
import tempfile
import unittest
import bboy_storage as st

class StorageTests(unittest.TestCase):
    def test_rom_geometry_16_seconds(self):
        p=st.example_current()
        self.assertEqual(p.allocated_bytes,230400)
        self.assertEqual(p.capacity_bytes,230400)
        self.assertEqual(p.total_seconds,16)
        self.assertEqual(p.remaining_seconds,0)
    def test_flexible_fit_break(self):
        p=st.compute_budget({'A':10,'B':2,'C':4})
        self.assertTrue(p.fits)
        self.assertEqual([v.payload_bytes for v in p.slots],[144000,28800,57600])
    def test_overall_budget_limit(self):
        p=st.compute_budget({'A':12,'B':3,'C':3})
        self.assertFalse(p.fits)
        self.assertEqual(p.over_bytes,2*14400)
        self.assertEqual(p.remaining_bytes,0)
    def test_partial_pool(self):
        p=st.compute_budget({'A':3,'B':1,'C':0})
        self.assertEqual(p.remaining_bytes,12*14400)
    def test_quantisation_rounds_up(self):
        self.assertEqual(st.frames_for_seconds(0.00001),1)
        self.assertEqual(st.frames_for_seconds(1),14400)
        self.assertEqual(st.frames_for_seconds(0.0),0)
    def test_refuses_bad_numbers(self):
        for value in (float('nan'),float('inf'),-1,3601,'3'):
            with self.assertRaises(ValueError):st.frames_for_seconds(value)
    def test_no_duplicate_or_missing_slots(self):
        with self.assertRaises(ValueError):st.compute_budget({'A':5,'B':5,'D':5})
    def test_future_is_not_verifiable(self):
        m=st.plan_record({'A':8,'B':4,'C':4})
        self.assertFalse(m['reference_pool_is_free_storage'])
        self.assertEqual(m['future_variable_length_bank'],'NOT IMPLEMENTED ON HARDWARE')
        self.assertNotIn('device_free_bytes',m)
        self.assertTrue(m['fits_reference_budget'])
    def test_save_planner_only(self):
        with tempfile.TemporaryDirectory() as td:
            name=Path(td)/'my.bbplan.json'
            st.save_plan(name,{'A':10,'B':2,'C':4})
            data=json.loads(name.read_text())
            self.assertEqual(data['allocations']['A']['payload_bytes'],144000)
            self.assertIn('PLANNING ONLY',data['status'])
            with self.assertRaises(ValueError):st.save_plan(Path(td)/'FM1.fwsc',{'A':10,'B':2,'C':4})
    def test_custom_budget_not_device(self):
        p=st.compute_budget({'A':2,'B':1,'C':2},capacity_bytes=100000)
        self.assertTrue(p.fits)
        with self.assertRaises(ValueError):st.compute_budget({'A':2,'B':1,'C':2},capacity_bytes=0)

if __name__=='__main__':unittest.main()
