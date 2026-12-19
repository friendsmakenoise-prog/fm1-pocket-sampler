"""B308 fail-closed comparator and two-voice image preflight tests."""
from __future__ import annotations
import copy
import inspect
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta308_two_voice_emulator_compare as b308


def fake_cases():
    return {'cases':[
        {'name':name,'case_pass':True,
         'words':{field:(i+1)*101+k for k,field in enumerate(b308.HASH_FIELDS)}}
        for i,(_,name) in enumerate(b308.harness.CASES)]}


class B308MatchedEmulatorGateTests(unittest.TestCase):
    def test_pinned_b307_zip_and_exact_elf_overlays(self):
        app,headers,sym,boot=b308.validated_new()
        self.assertEqual(len(app),185164)
        self.assertEqual(b308.sha(app),b308.APP_SHA)
        self.assertEqual(boot,0x0201cf12)
        self.assertEqual(b308.native.sym(sym,'b275_worker'),0x02000772)
        self.assertIn(b'for(unsigned i=0u;i<2u;i++)',headers['b250_render.h'])
        self.assertEqual(b308.RESULTS['nine_call_sites_verified'],True)

    def test_b301_to_b307_only_two_render_loop_bounds(self):
        image,headers,aliases,pcs=b308.candidate_fixture()
        self.assertEqual(b308.RESULTS['b307_boot_hook'],'0x201cf12')
        self.assertEqual(pcs['normal_loop'],0x02017576)
        self.assertEqual(pcs['b275_worker'],0x02000772)
        self.assertEqual(image[b308.layout.APP-b308.layout.BASE:
                     b308.layout.APP-b308.layout.BASE+b308.APP_BYTES].hex()[:16],
                     b308.validated_new()[0].hex()[:16])

    def test_exact_nine_existing_cases_and_comparator(self):
        names={n for _,n in b308.harness.CASES}
        self.assertEqual(len(names),9)
        identical=fake_cases()
        checks=b308.compare(identical,copy.deepcopy(identical))
        self.assertEqual(set(checks),names)

    def test_changed_audio_or_state_must_stop(self):
        original=fake_cases()
        modified=copy.deepcopy(original)
        modified['cases'][3]['words']['audio_hash']+=1
        with self.assertRaisesRegex(ValueError,'STOP B308'):
            b308.compare(original,modified)
        modified=copy.deepcopy(original)
        modified['cases'][7]['words']['drum_gain_hash']+=1
        with self.assertRaisesRegex(ValueError,'STOP B308'):
            b308.compare(original,modified)

    def test_missing_or_failed_emulator_case_must_stop(self):
        original=fake_cases()
        missing=copy.deepcopy(original)
        missing['cases'].pop()
        with self.assertRaisesRegex(ValueError,'STOP B308'):
            b308.compare(original,missing)
        failed=copy.deepcopy(original)
        failed['cases'][0]['case_pass']=False
        with self.assertRaisesRegex(ValueError,'STOP B308'):
            b308.compare(original,failed)

    def test_no_flash_or_unfounded_performance_claim(self):
        source=inspect.getsource(b308)
        self.assertIn("'hardware_timing_proven':False",source)
        self.assertIn("'native_instruction_timing_comparison_proven':False",source)
        self.assertIn("'flash_approved':False",source)
        self.assertIn("'firmware_generated':False",source)
        self.assertIn("'emulator_timing_calibrated':False",source)
        self.assertTrue(b308.OUTPUT.endswith('REVIEW_ONLY.zip'))


if __name__=='__main__':
    unittest.main()
