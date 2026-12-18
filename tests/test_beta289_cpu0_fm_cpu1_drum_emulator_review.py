import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
SPEC=importlib.util.spec_from_file_location(
    'b289',ROOT/'scripts/beta289_cpu0_fm_cpu1_drum_emulator_review.py')
b289=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b289)

class B289NativeEmulatorTests(unittest.TestCase):
    def test_exact_owner_b288_review_provenance(self):
        self.assertEqual(b289.NATIVE_ZIP_SHA,
            '2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37')
        self.assertEqual(b289.NATIVE_ELF_SHA,
            'c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5')
        self.assertEqual(b289.NATIVE_APP_SHA,
            '88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e')

    def test_actual_linked_boot_call_is_fixed(self):
        self.assertEqual(b289.BOOT_HOOK,0x0201cefe)
        self.assertEqual(b289.call(b289.BOOT_HOOK,0x02017562),
                         bytes.fromhex('bfea30d3'))
        self.assertEqual(b289.REPORT,0x01c1f2a0)
        self.assertLess(b289.REPORT+128,b289.RAM_LIMIT-b289.RESERVE+1)

    def test_b286_r2_harness_preserves_nine_cases(self):
        self.assertEqual(len(b289.harness.CASES),9)
        self.assertIn((2,'parallel_digest_fault'),b289.harness.CASES)
        self.assertIn((11,'parallel_16_retrigger'),b289.harness.CASES)
        src=b289.harness.retrigger_source().decode()
        self.assertIn('extern const volatile uint32_t b253_case;',src)
        self.assertIn('Q[22]=b228_mb.pad0[6];',src)

    def test_review_only_output(self):
        self.assertIn('REVIEW_ONLY.zip',b289.OUTNAME)
        self.assertNotIn('.fwsc',b289.OUTNAME)
        self.assertEqual(b289.RESERVE,3072)
        self.assertEqual(b289.OVERLAY,0x02040000)

    def test_fail_closed_gate(self):
        with self.assertRaisesRegex(ValueError,'STOP B289'):
            b289.need(False,'simulated source pin mismatch')

if __name__=='__main__':
    unittest.main()
