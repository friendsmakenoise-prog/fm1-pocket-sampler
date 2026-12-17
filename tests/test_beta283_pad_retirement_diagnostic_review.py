import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('b283', ROOT/'scripts/beta283_pad_retirement_diagnostic_review.py')
b283=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b283)

class B283RetirementTests(unittest.TestCase):
    def test_source_fails_closed_if_anchor_changes(self):
        with self.assertRaisesRegex(ValueError,'STOP B283'):
            b283.transport('incorrect source')

    def test_first_failure_word(self):
        example='#define M b228_mb\n'+ '\n'.join([
            '    if(!parked || !held){failed=1;return 0;}',
            '    for(i=0;i<64u;i++)if(b228_stack[i]!=MARK){failed=1;return 0;}',
            '    if(failed || inflight)return B250_FATAL;',
            '    if(M.bad || M.seq!=sequence || M.ack!=sequence || sequence==0xffffffffu)',
            '        return b251_quiet()?0:B250_FATAL;',
            '    return b251_quiet()?B250_QUIESCENT:B250_FATAL;'
        ])+'\n'
        changed=b283.transport(example)
        self.assertIn('if(!*p)*p=reason',changed)
        self.assertIn('b283_note(1u)',changed)
        self.assertIn('b283_note(2u)',changed)
        self.assertIn('b283_note(9u)',changed)
        self.assertIn('b283_note(10u)',changed)

    def test_digest_latch_precedes_retirement(self):
        example='    if(status==B250_DONE && !link->retire(link->ctx))return B250_FATAL;\n'
        changed=b283.render(example)
        self.assertLess(changed.index('b283_note_digest();'),changed.index('link->retire(link->ctx)'))

    def test_footer_reuses_existing_strip(self):
        example=('    if(was){READY=0;REASON=ok&&retired_clean()?B265_FLASH:B265_WORK;}\n'
                 '    bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);\n')
        changed=b283.policy(example)
        self.assertIn('WORK/JOB',changed)
        self.assertIn('WORK/DIGEST',changed)
        self.assertIn('WORK/FLASH',changed)
        self.assertIn('if(!gate()[6])gate()[6]=11u',changed)
        self.assertEqual(changed.count('bb903_text('),1)

    def test_review_bundle_reads_repo_without_writing(self):
        files=b283.build_bundle(ROOT)
        self.assertEqual(set(files),{'proposed/b251_transport.c','proposed/b250_render.h',
                                      'proposed/b265_live.c','receipt.json','README.txt'})
        self.assertIn(b'"firmware_generated": false',files['receipt.json'])
        self.assertIn(b'"hardware_access": false',files['receipt.json'])

if __name__=='__main__':
    unittest.main()
