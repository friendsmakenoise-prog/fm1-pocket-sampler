import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
SPEC=importlib.util.spec_from_file_location(
 'b290',ROOT/'scripts/beta290_drum_only_fm855_overlay_native_review.py')
b290=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b290)

class B290NativeOverlayReviewTests(unittest.TestCase):
    def test_new_nine_original_hook_addresses(self):
        hooks=(*b290.AUTO_HOOKS,b290.FILTER_HOOK)
        self.assertEqual(len(hooks),9)
        self.assertEqual(len({x[0] for x in hooks}),9)
        self.assertEqual(b290.AUTO_HOOKS[0],(0x0201cdc4,'show_normal','b265_prepare'))
        self.assertEqual(b290.AUTO_HOOKS[1],(0x0201b004,'bb_audio_service','b265_poll'))
        self.assertEqual(b290.AUTO_HOOKS[2],(0x0201ea60,'b251_quiet','b265_flash_quiet'))
        self.assertEqual(b290.AUTO_HOOKS[3],(0x02000ce4,'b251_quiet','b265_audio_quiet'))
        self.assertEqual([x[0] for x in b290.AUTO_HOOKS[4:]],
            [0x0200b776,0x0200b78c,0x0200b7a2,0x0200b7b6])
        self.assertEqual(b290.FILTER_HOOK,(0x02001988,'b237_run','b271_filter'))

    def test_parent_and_old_overlay_are_exact_hash_pinned(self):
        self.assertEqual(b290.B288_SHA,
          '2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37')
        self.assertEqual(b290.B288_ELF_SHA,
          'c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5')
        self.assertEqual(b290.B288_APP_SHA,
          '88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e')
        self.assertEqual(b290.B285_SHA,
          '6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2')

    def test_real_linked_source_preflight(self):
        # The matching R1 archive should remain in the user's B288 build dir,
        # and B285's previous native review must still exist unmodified.
        first,second,elf,r288,r285=b290.load_pins()
        self.addCleanup(first.close)
        self.addCleanup(second.close)
        sy=b290.prior.symbols(first.read('symbols.txt').decode())
        image,_=b290.parent_image(elf,sy)
        self.assertEqual(len(image),182232)
        self.assertEqual(b290.digest(image),b290.B288_APP_SHA)
        aliases=b290.aliases_from_b285(second,sy)
        self.assertEqual(len(aliases),53)
        b290.prior.AUTO_HOOKS=b290.AUTO_HOOKS
        b290.prior.FILTER_HOOK=b290.FILTER_HOOK
        result=b290.prior.verify_hook_source(
            image,sy,first.read('text_disassembly.txt').decode())
        self.assertEqual(len(result),9)

    def test_zero_additional_static_ram_requirement(self):
        self.assertEqual(b290.FREE,5876)
        self.assertEqual(b290.RESERVE,3072)
        self.assertEqual(b290.FREE-b290.RESERVE,2804)
        self.assertEqual(b290.BANK_START,0x5a000)
        self.assertTrue(b290.OUTPUT.endswith('_REVIEW_ONLY.zip'))

    def test_changed_input_fails_closed(self):
        with self.assertRaisesRegex(ValueError,'STOP B290'):
            b290.need(False,'simulated original CALL mismatch')

if __name__=='__main__':
    unittest.main()
