import importlib.util
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b292',ROOT/'scripts/beta292_integrated_silent_flash_emulator_review.py')
b292=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b292)

class IntegratedSilentFlashEmulatorTests(unittest.TestCase):
    def test_exact_reference_image_and_evidence_pins(self):
        self.assertEqual(
            b292.B291_EVIDENCE_SHA,
            '616b5f44d69ffd24a64f805ac939af9bfb6f438c9bb038bc86ae1bfef71c29c2')
        self.assertEqual(b292.b291.B290_APP_SHA,
            '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')

    def test_32_block_serial_cpu1_flash_cases(self):
        self.assertEqual(len(b292.PASSES),3)
        self.assertEqual({m for m,_ in b292.PASSES},{12,13,14})
        self.assertEqual(len(b292.FIELDS),32)
        self.assertEqual(b292.FIELDS[23],'silence_confirmed')
        self.assertEqual(b292.FIELDS[30],'reason_before_audio_stop')
        self.assertEqual(b292.FIELDS[31],'reason_after_audio_stop')
        self.assertEqual(b292.TRACE,
             ('b253_run','b265_flash_quiet','b250_audio_fault'))
        # b253_done spins forever; tracing it fills all 64 event slots.
        self.assertNotIn('b253_done',b292.TRACE)

    def test_emulator_only_source_keeps_b251_deadlines(self):
        c=b292.source().decode()
        self.assertIn('extern int b265_flash_quiet(void);',c)
        self.assertIn('Q[29]=(uint32_t)b265_flash_quiet();',c)
        self.assertIn('for(unsigned n=1u;n<32u;n++)',c)
        self.assertIn('bb_sample_voice[j].active=0u;',c)
        self.assertIn('Q[30]=b228_mb.pad0[4];',c)
        self.assertIn('Q[31]=b228_mb.pad0[4];',c)
        self.assertIn('b253_case!=14u',c)
        self.assertIn('b251_begin_half(TIMER);',c)
        self.assertNotIn('JOB_TICKS 48000',c)

    def test_real_b290_flash_quiet_symbol_is_bound_for_emulator_linker(self):
        image,headers,aliases,pcs=b292.fixture()
        self.assertIn('b265_flash_quiet',aliases)
        self.assertEqual(aliases['b265_flash_quiet'],pcs['b265_flash_quiet'])
        self.assertGreater(pcs['b265_flash_quiet'],b292.b291.APP)
        self.assertLess(pcs['b265_flash_quiet'],
                        b292.b291.APP+b292.b291.B290_LEN)

    def test_original_generator_survives_shared_harness_hook(self):
        # Regression for the owner's B292 STOP archive: after the runner
        # assigns harness.retrigger_source=source, source() must not call
        # itself recursively (RecursionError before any emulator case).
        self.assertIsNot(b292.ORIGINAL_RETRIGGER_SOURCE,b292.source)
        original=b292.ORIGINAL_RETRIGGER_SOURCE
        self.assertIs(b292.harness.retrigger_source,original)
        with patch.object(b292.harness,'retrigger_source',b292.source):
            generated=b292.source().decode()
            self.assertIn('Q[29]=(uint32_t)b265_flash_quiet();',generated)
            self.assertIn('for(unsigned n=1u;n<32u;n++)',generated)
        self.assertIs(b292.harness.retrigger_source,original)

    @staticmethod
    def synthetic_log(mode, flash_before=40, flash_after=None, done=True):
        # Isolate R3's *acceptance parser* from expensive native emulation.
        # Owner R2 proved 40 startup flash callbacks consume the 64-hit cap
        # before the 32 audio render events can be captured in parallel.
        if flash_after is None:flash_after=(1 if mode==13 else 0)
        parallel=mode in (12,13)
        total=128 if parallel else 0
        values=dict(magic=0xb253d00d,phase=(5 if done else 4),mode=mode,
            active=7,boot_audio=1,stop_audio=0,held=1,
            link_disabled=1,canary=1,drum_voices=4,
            silence_confirmed=1,additional_renders=31,
            audio_hash=0x12345678,audio_hash_before_stop=0x12345678,
            seq=total,ack=total,seq_before_stop=total,
            ack_before_stop=total,joins=total,
            seq_after_first_render=(4 if parallel else 0),
            started=int(parallel),retired=int(parallel),
            flash_quiet_result=int(mode==13),
            reason_before_audio_stop=(2 if mode==13 else 0))
        pcs=dict(b253_run=0x02040000,b265_flash_quiet=0x0202c9fc,
                 b250_audio_fault=0x02000c58)
        events=['break c0 pc=0x0202c9fc [1]']*flash_before
        events+=['break c0 pc=0x02040000 [2]']
        events+=['break c0 pc=0x0202c9fc [3]']*flash_after
        # Completion must be proved by phase=5 in SRAM, never a breakpoint
        # at b253_done's infinite parking loop.
        words=[values.get(name,0) for name in b292.FIELDS]
        dumps=[
            f'0x{b292.REPORT+i*4:08x}: '+
            ' '.join(f'{n:08x}' for n in words[i:i+8])
            for i in range(0,len(words),8)]
        return '\n'.join(events+dumps),pcs

    def test_pre_boot_flash_callbacks_do_not_exhaust_or_fake_failure(self):
        for mode,_ in b292.PASSES:
            with self.subTest(mode=mode):
                log,pcs=self.synthetic_log(mode)
                result=b292.parse(log,pcs,mode)
                self.assertTrue(result['case_pass'],result)
                self.assertEqual(result['startup_flash_quiet_calls'],40)
                self.assertEqual(result['test_flash_quiet_calls'],
                                 1 if mode==13 else 0)
                self.assertLess(result['breakpoint_events'],64)

    def test_missing_real_explicit_flash_call_fails_closed(self):
        log,pcs=self.synthetic_log(13,flash_after=0)
        self.assertFalse(b292.parse(log,pcs,13)['case_pass'])

    def test_missing_test_completion_fails_closed(self):
        # An incomplete report has phase=4; no b253_done trace is needed.
        log,pcs=self.synthetic_log(14,done=False)
        self.assertFalse(b292.parse(log,pcs,14)['case_pass'])

    def test_trace_does_not_repeat_park_loop_breakpoint(self):
        log,pcs=self.synthetic_log(14)
        self.assertNotIn('0x02040520',log)
        result=b292.parse(log,pcs,14)
        self.assertTrue(result['case_pass'],result)
        self.assertEqual(result['breakpoint_events'],41)

    def test_fail_closed_parser_on_missing_log(self):
        for mode,_ in b292.PASSES:
            r=b292.parse('',{},mode)
            self.assertFalse(r['case_pass'])

    def test_serial_and_parallel_evidence_different_requirements(self):
        self.assertEqual(b292.PASSES[0],(14,'serial_silent_32'))
        self.assertEqual(b292.PASSES[2],(13,'cpu1_silent_then_flash_quiet'))
        self.assertEqual(b292.REPORT,0x01c1f2a0)

    def test_refuse_unpinned_result(self):
        with self.assertRaisesRegex(ValueError,'STOP B292'):
            b292.need(False,'missing exact input')
        self.assertTrue(b292.B292_OUTPUT.endswith('REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b292.B292_OUTPUT)

if __name__=='__main__':
    unittest.main()
