import importlib.util
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta301_fast_drum_fm855_overlay_native_review as b301
import beta290_drum_only_fm855_overlay_native_review as b290
import beta276_fm854_drum_rebase_review as prior

class FastDrumFilterRebaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b288=b301.zipped(b301.B288_NAME,b301.B288_SHA,'B288_DRUM_ONLY_NATIVE_*')
        cls.b300=b301.zipped(b301.B300_NAME,b301.B300_SHA,'B300_FAST32_NATIVE_*')

    @classmethod
    def tearDownClass(cls):
        cls.b288.close()
        cls.b300.close()

    def test_critical_filter_header_difference_fail_closed(self):
        exact=self.b288.read('b237_filter.h')
        repo=(ROOT/'hardware/ac791n/project/b237_filter.h').read_bytes()
        self.assertEqual(b301.sha(exact),b301.FILTER_SHA)
        self.assertIn(b'int64_t b237_run(b237_filter *s,int64_t input);',exact)
        self.assertNotIn(b'static inline int64_t b237_run(',exact)
        # The source used by B300 without this restored header is NOT
        # equivalent to the accepted B288 native filter protocol.
        self.assertNotEqual(exact,repo)

    def test_old_b288_semantics_find_all_nine_original_hooks(self):
        elf=self.b288.read('B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf')
        sy=prior.symbols(self.b288.read('symbols.txt').decode())
        image=b301.section_image(elf,sy)
        hooks=b301.hook_sites(image,sy,self.b288.read('text_disassembly.txt').decode())
        self.assertEqual([int(h['address'],16) for h in hooks],
          [h[0] for h in (*b290.AUTO_HOOKS,b290.FILTER_HOOK)])
        self.assertEqual(len(hooks),9)
        self.assertEqual(hooks[-1]['original'],'b237_run')
        self.assertEqual(hooks[-1]['replacement'],'b271_filter')

    def test_b300_missing_filter_call_is_detected_not_patched(self):
        elf=self.b300.read('B300_FAST32_FULL_NATIVE_REVIEW_ONLY.elf')
        sy=prior.symbols(self.b300.read('symbols.txt').decode())
        image=b301.section_image(elf,sy)
        with self.assertRaisesRegex(ValueError,'STOP B301: original resonant filter'):
            b301.hook_sites(image,sy,self.b300.read('text_disassembly.txt').decode())

    def test_native_binary_and_review_only_pins(self):
        self.assertEqual(b301.B300_SHA,
          '87de65b471487dcf7ea5e1b2b3abb1e04518ebeacfefe1a8d611fca39fbdd22f')
        self.assertEqual(b301.B300_ELF_SHA,
          '2c0cc294d5f5927f56184d1a2410a531584b86be5b0c5e6cba835ce58d5b202a')
        self.assertTrue(b301.OUTPUT.endswith('_REVIEW_ONLY.zip'))
        self.assertEqual(b301.RAM_TOP-b301.RESERVE,0x01c1f400)

if __name__=='__main__':
    unittest.main()
