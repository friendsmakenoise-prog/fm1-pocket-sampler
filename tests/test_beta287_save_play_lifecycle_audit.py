import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location(
    'b287',ROOT/'scripts/beta287_save_play_lifecycle_audit.py')
b287=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b287)

class SavePlayLifecycleTests(unittest.TestCase):
    def test_real_source_control_edges(self):
        paths={name:(ROOT/path).read_bytes() for name,path in b287.FILES.items()}
        results=b287.source_checks(paths)
        self.assertGreaterEqual(len(results),12)
        self.assertTrue(all(results.values()))

    def test_compiled_existing_core_policy_host_regression(self):
        paths={name:(ROOT/path).read_bytes() for name,path in b287.FILES.items()}
        actual=b287.host_policy_test(paths)
        self.assertIn('PASS:',actual)
        self.assertIn('retirement',actual)

    def test_original_play_edge_is_not_drum_pad_trigger(self):
        c=(ROOT/b287.FILES['policy']).read_text()
        self.assertIn('buttons==4096u',c)
        self.assertNotIn('pad_velocity',c)

    def test_changed_source_fails_closed(self):
        paths={name:(ROOT/path).read_bytes() for name,path in b287.FILES.items()}
        paths['auto']=b'replaced'
        with self.assertRaisesRegex(ValueError,'STOP B287'):
            b287.source_checks(paths)

    def test_report_does_not_claim_hardware_cause(self):
        r=b287.inspect(compile_host=False)
        self.assertFalse(r['physical_root_cause_confirmed'])
        self.assertFalse(r['device_access'])
        self.assertFalse(r['firmware_generated'])
        self.assertFalse(r['flash_approved'])
        self.assertEqual(len(r['owner_hardware_repro']),3)

if __name__=='__main__':
    unittest.main()
