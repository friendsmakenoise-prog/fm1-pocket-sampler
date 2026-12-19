"""B310 review-only ACK instruction, timeline and deadline negative tests."""
from __future__ import annotations
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta310_ack_deadline_emulator_review as b310


def fabricated_log(missing=None,late_join=False,duplicates=False):
    pcs={key:0x2001000+8*i for i,key in enumerate(b310.TRACE)}
    events=[]
    for i in range(4):
        base=1000+200*i
        for name,core,offset in (
            ('b275_snapshot',0,0),
            ('b251_compute',1,10),
            ('b275_worker',1,20),
            ('b309_join',0,90 if late_join else 30),
            ('b310_ack_store',1,75)):
            if missing==(i,name):continue
            events.append((base+offset,core,pcs[name]))
    events.sort()
    if duplicates:events.append((2000,1,pcs['b310_ack_store']))
    log='\n'.join('break c%d pc=0x%x [%d]'%(core,pc,step)
                  for step,core,pc in events)
    return log,pcs


class B310AckDeadlineGate(unittest.TestCase):
    def test_synthetic_ack_before_and_after_cpu0_join(self):
        log,pc=fabricated_log()
        d=b310.parse_timeline(log,pc,'parallel_16')
        self.assertEqual(len(d['jobs']),4)
        self.assertEqual(d['jobs'][0]['join_minus_ack_store_global_steps'],-45)
        self.assertTrue(d['jobs'][0]['join_before_ack_store_instruction'])
        log,pc=fabricated_log(late_join=True)
        d=b310.parse_timeline(log,pc,'parallel_4')
        self.assertEqual(d['jobs'][0]['join_minus_ack_store_global_steps'],15)

    def test_missing_ack_and_wrong_order_stop(self):
        log,pc=fabricated_log(missing=(3,'b310_ack_store'))
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.parse_timeline(log,pc,'parallel_16')
        log,pc=fabricated_log(duplicates=True)
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.parse_timeline(log,pc,'parallel_16')

    def test_ack_store_disassembly_guard_and_reordering_stop(self):
        base=0x01c0293c
        ins=['nop']*27
        ins[1]='r5 = 29481792'
        ins[8]='[r5+76] = r2'
        ins[10]='[r5+80] = r3'
        ins[12]='[r5+96] = r4'
        ins[13]='csync'
        ins[15]='[r5+72] = r4'
        ins[16]='csync'
        def make(items):
            return 'b251_idle:\n'+'\n'.join(
                ' %x:    20 00              %s'%(base+i*2,op)
                for i,op in enumerate(items))+'\nother:\n'
        self.assertEqual(b310.ack_store_pc(make(ins),base),base+30)
        # Real B307 JieLi .ram_text code uses r1 = r4 + 72,
        # then publishes fields at offsets +4,+8,+24,+0.
        rebased=list(ins)
        rebased[1]='r4 = 29481792'
        rebased[7]='r1 = r4 + 72'
        rebased[8]='[r1+4] = r0'
        rebased[10]='[r1+8] = r0'
        rebased[12]='[r1+24] = r5'
        rebased[15]='[r1+0] = r5'
        self.assertEqual(b310.ack_store_pc(make(rebased),base),base+30)
        changed=list(rebased)
        changed[1]='r4 = 29481796'
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.ack_store_pc(make(changed),base)
        changed=list(rebased)
        changed[14]='r1 = r2 + 72'
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.ack_store_pc(make(changed),base)
        changed=list(rebased)
        changed[15]='[r1+0] = r4'
        changed[16]='nop'
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.ack_store_pc(make(changed),base)
        # Reproduce real B310 failure: JieLi objdump omits the
        # b251_idle: label but still emits native instructions and PCs.
        anonymous=make(ins).replace('b251_idle:\n','Disassembly of section .ram_text:\n')
        self.assertEqual(b310.ack_store_pc(anonymous,base),base+30)
        symbol_line=f'{base:08x} l     F .ram_text        000000c8 b251_idle\n'
        self.assertEqual(
            b310.native_function_size(symbol_line,'.ram_text','b251_idle'),
            0xc8)
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.native_function_size(symbol_line,'.text','b251_idle')
        broken=list(ins)
        broken[16]='nop'
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.ack_store_pc(make(broken),base)
        reordered=list(ins)
        reordered[12],reordered[15]=reordered[15],reordered[12]
        with self.assertRaisesRegex(ValueError,'STOP B310'):
            b310.ack_store_pc(make(reordered),base)

    def test_guard_model_distinguishes_late_join(self):
        rows=b310.synthetic_guard_sweep()
        self.assertEqual(len(rows),16)
        corner=next(x for x in rows
                    if x['synthetic_voice_ticks']==12000
                    and x['synthetic_drum_ticks']==2000)
        self.assertFalse(corner['one_voice']['retire_even_if_cpu1_finished_before_join'])
        self.assertTrue(corner['two_voice']['retire_even_if_cpu1_finished_before_join'])
        self.assertFalse(corner['two_voice']['ack_can_be_observed_before_original_guard'])

    def test_exact_b307_ram_ack_store_bytes_from_linked_elf(self):
        # Independent opcode proof, not a fixture derived from Python regex.
        with zipfile.ZipFile(b310.baseline.locate()) as z:
            elf=z.read('B301_FAST32_FILTER_CALL_NATIVE_REVIEW_ONLY.elf')
        address,ram=b310.baseline.native.elf_sections(elf)['.ram_text']
        expected=bytes.fromhex(
            '90 61 90 62 95 66 20 00 95 60 20 00')
        site=0x01c029c2-address
        self.assertEqual(ram[site:site+len(expected)],expected)
        self.assertEqual(address+site+8,0x01c029ca)

    def test_production_native_marker_preflight(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)
            a,ag=b310.read_native(False,path)
            b,bg=b310.read_native(True,path)
            for pcs,guard in ((a,ag),(b,bg)):
                self.assertEqual(set(pcs),{'b309_join','b310_ack_store'})
                self.assertTrue(0x1c00000<pcs['b310_ack_store']<0x1c20000)
                self.assertEqual(guard['worker_limit_original_ticks'],24000)
                self.assertEqual(guard['half_limit_original_ticks'],120000)
            self.assertEqual(a['b309_join'],0x0201e994)
            self.assertEqual(b['b309_join'],0x0201e980)
            self.assertEqual(b['b310_ack_store'],0x01c029ca)

    def test_review_only_no_physical_timing_claim(self):
        self.assertEqual(len(b310.TRACE),8)
        self.assertTrue(b310.OUTPUT.endswith('REVIEW_ONLY.zip'))
        for key in ('bb_fm_render','b251_compute','b275_worker',
                    'b275_snapshot','b283_note_digest','b250_audio_fault'):
            self.assertIn(key,b310.TRACE)
        self.assertIn('BEFORE executing the store',b310.__doc__)
        self.assertIn('parallel_digest_fault',b310.CASES)


if __name__=='__main__':
    unittest.main()
