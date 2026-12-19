"""B307 offline evidence/source gate. Never touches FM-1 hardware."""
from __future__ import annotations
import hashlib
import inspect
import json
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta307_two_voice_native_review as b307
import beta306_cpu_overlap_source_matrix_review as b306


class TwoVoiceNativeSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b306=b307.zipped(b307.B306_NAME,b307.B306_SHA,'B306_CPU_OVERLAP_*')
        cls.b300=b307.zipped(b307.B300_NAME,b307.B300_SHA,'B300_FAST32_NATIVE_*')
        cls.b288=b307.zipped(b307.B288_NAME,b307.B288_SHA,'B288_DRUM_ONLY_NATIVE_*')
        cls.b301=b307.zipped(
            'B301_FAST_DRUM_FM855_OVERLAY_NATIVE_REVIEW_ONLY.zip',
            '72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6',
            'B301_FAST32_OVERLAY_*')

    @classmethod
    def tearDownClass(cls):
        for z in (cls.b306,cls.b300,cls.b288,cls.b301):z.close()

    def test_b306_source_evidence_is_exact(self):
        r=json.loads(self.b306.read('receipt.json'))
        self.assertTrue(r['guards_pass'])
        self.assertFalse(r['native_compiled'])
        self.assertFalse(r['firmware_generated'])
        self.assertFalse(r['flash_approved'])
        self.assertEqual(len(r['variants']),4)
        self.assertTrue(all(v['all_five_host_mock_cases_pass'] for v in r['variants']))

    def test_two_voice_header_is_only_two_loop_bound_changes(self):
        original=self.b300.read('b250_render.h')
        self.assertEqual(original,self.b301.read('b250_render.h'))
        self.assertEqual(original,self.b288.read('b250_render.h'))
        self.assertEqual(b307.sha(original),b306.HEADER_SHA)
        chosen=self.b306.read(
            'CPU0_2_VOICES_BEFORE_JOIN_REVIEW_ONLY/b250_render.h')
        self.assertEqual(b307.sha(chosen),b307.OVERLAP_HEADER_SHA)
        self.assertEqual(chosen,b306.variant(original.decode(),2).encode())
        self.assertIn(b'for(unsigned i=0u;i<2u;i++)',chosen)
        self.assertIn(b'for(unsigned i=2u;i<7u;i++)',chosen)
        self.assertNotIn(b'FM-1_858',chosen)

    def test_handoff_mock_matches_two_voice_renderer_not_old_one_voice(self):
        receipt=json.loads(self.b306.read('receipt.json'))
        name='CPU0_2_VOICES_BEFORE_JOIN_REVIEW_ONLY/b288_protocol_host.c'
        actual=self.b306.read(name)
        original=self.b288.read('b288_protocol_host.c').decode('utf-8')
        expected=b306.test_fixture(original,2).encode('utf-8')
        self.assertEqual(actual,expected)
        self.assertEqual(b307.sha(actual),
                         receipt['variants'][1]['host_fixture_sha256'])
        self.assertEqual(actual.count(b'assert(rendered==2u);'),2)
        self.assertNotIn(b'assert(rendered==1u);',actual)
        script=inspect.getsource(b307.main)
        self.assertIn("(out/'b288_protocol_host.c').write_bytes(handoff)",
                      script)
        self.assertNotIn("'bboy_msfa_core.h','b288_protocol_host.c'",script)

    def test_exact_parent_application_and_filter_header_provenance(self):
        self.assertEqual(b307.sha(self.b301.read('b237_filter.h')),
            b307.FILTER_SHA)
        self.assertEqual(b307.sha(self.b301.read(
            'B301_FAST32_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin')),
            '1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece')
        self.assertEqual(self.b301.read('b237_filter.h'),
                         self.b288.read('b237_filter.h'))
        self.assertEqual(b307.sha(self.b300.read('main_b300.c')),
                         b307.B300_MAIN_SHA)

    def test_no_firmware_and_all_nine_original_hooks_are_rechecked(self):
        code=inspect.getsource(b307.main)
        self.assertIn('hooks=hook_sites(base,sy,dis)',code)
        self.assertIn("len(spec)==9",inspect.getsource(b307.hook_sites))
        self.assertIn("'b271_fast.c'",code)
        self.assertIn("out/name).write_bytes(old.read(name))",code)
        self.assertIn("original_render=source.read('b250_render.h')",code)
        self.assertIn("overlap.read(",code)
        self.assertIn("'-DB275_REVIEW_DRUM'",code)
        self.assertIn("'flash_approved':False",code)
        self.assertNotIn(".fwsc",code.lower())
        self.assertTrue(b307.OUTPUT.endswith('REVIEW_ONLY.zip'))
        self.assertEqual(b307.OVERLAP_VOICES,2)

if __name__=='__main__':
    unittest.main()
