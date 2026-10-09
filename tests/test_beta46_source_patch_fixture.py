#!/usr/bin/env python3
"""Exercise the actual isolated source transformation with realistic C fragments.

Not a hardware compile; demonstrates exact anchors, changes and failure-closed
source-identity behaviour without requiring JieLi or local SLOOP dependency.
"""
from pathlib import Path
import importlib.util
import ast
import unittest

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'hardware/ac791n/tools/build_beta46.py'
F=ROOT/'hardware/ac791n/tools/factory46_bank.py'
spec=importlib.util.spec_from_file_location('factory46fixture',F)
factory=importlib.util.module_from_spec(spec);spec.loader.exec_module(factory)

class FakeBase:
    @staticmethod
    def _find_matching_brace(src,pos):
        depth=0
        for j in range(pos,len(src)):
            if src[j]=='{':depth+=1
            if src[j]=='}':
                depth-=1
                if not depth:return j
        raise ValueError('unterminated C function')

nodes=ast.parse(B.read_text()).body
fnodes=[n for n in nodes if isinstance(n,ast.FunctionDef) and n.name in ('patch_factory_sound','change_once')]
mod=ast.fix_missing_locations(ast.Module(body=fnodes,type_ignores=[]))
ns={'factory':factory,'base':FakeBase(),'__builtins__':__builtins__}
exec(compile(mod,str(B),'exec'),ns)
patch=ns['patch_factory_sound']

TEST_SOURCE='''
static const char BBOY_STARTUP[] __attribute__((used)) = "BBOY STARTUP 945";
static const char BB440_PARITY_MARKER[] __attribute__((used)) = "SEQ DESKTOP PARITY 945";
static const char BB445_HELD_MARKER[] __attribute__((used)) = "FM HELD NOTE CAPTURE 945";
static const char BB_PRODUCT[] = "FM-1_945";
static volatile uint8_t bb_patch_index;
static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps)
{
    int32_t n;
    if (!steps) return;
    n = (int32_t)bb_patch_index + steps;
    while (n < 0) n += (int32_t)BB_PATCH_COUNT;
    while (n >= (int32_t)BB_PATCH_COUNT) n -= (int32_t)BB_PATCH_COUNT;
    bb_patch_index = (uint8_t)n;
}
static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)
{
    bb_msfa_voice_init(&bb_voice, BB_DX7_VOICE_BANK[bb_patch_index], (uint8_t)(53u + key), 100u);
}
static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    char p[8]="PATCH A"; p[6]=(char)('A'+bb_patch_index);
    bb903_text(px,sy,8,50,p,BB_CYAN,2);
    bb903_text(px,sy,8,108,"PRESETS = PATCH A-E",BB_GREEN,1);
}
'''

class PatchFixture(unittest.TestCase):
    def test_patch_applies_to_baseline(self):
        s=patch(TEST_SOURCE)
        self.assertIn('"BBOY STARTUP 946"',s)
        self.assertIn('"SEQ DESKTOP PARITY 946"',s)
        self.assertIn('"FM HELD NOTE CAPTURE 945"',s)
        self.assertIn('BB46_FACTORY_VCED[8][155]',s)
        self.assertIn('BB46_FACTORY_VCED[bb46_factory_index]',s)
        self.assertIn(': BB_DX7_VOICE_BANK[bb_patch_index]',s)
        self.assertIn('bb46_factory_index < BB46_FACTORY_COUNT',s)
        self.assertIn('BB46_FACTORY_NAMES[bb46_factory_index]',s)
        self.assertIn('ENGINEERING',s)
        self.assertIn('bb46_factory_index=(uint8_t)n;',s)
        self.assertIn('bb_patch_index = (uint8_t)n;',s)
        self.assertNotIn('PRESETS = PATCH A-E',s)
        self.assertIn('FM-1_946',s)

    def test_prevent_wrong_source_version(self):
        with self.assertRaises(SystemExit):patch(TEST_SOURCE.replace('BBOY STARTUP 945','BBOY STARTUP 940'))

    def test_duplicate_selector_anchors_rejected(self):
        with self.assertRaises(SystemExit):patch(TEST_SOURCE.replace('bb_patch_index = (uint8_t)n;', 'bb_patch_index = (uint8_t)n;\n    bb_patch_index = (uint8_t)n;'))

if __name__=='__main__':unittest.main()
