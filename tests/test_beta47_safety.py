"""Beta 4.7 offline tests: generated-source anchors and poly voice C model."""
import ast
import pathlib
import subprocess
import tempfile
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATH = ROOT / 'hardware/ac791n/tools/build_beta47.py'
source = PATH.read_text()
tree = ast.parse(source)
keep = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.Assign)) and (
    isinstance(node, ast.FunctionDef) and node.name in ('once','cfunc','patch_poly_source') or
    isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ('POLY_GLOBALS','POLY_HELPERS'))]
mod = ast.Module(body=keep, type_ignores=[])


def find_brace(s, op):
    depth = 0
    for i in range(op,len(s)):
        if s[i] == '{': depth += 1
        elif s[i] == '}':
            depth -= 1
            if depth == 0: return i
    raise ValueError('unterminated fixture')

ns={'base':types.SimpleNamespace(_find_matching_brace=find_brace)}
exec(compile(mod,'beta47-extracted','exec'),ns)

BASE = r'''
const char *a="BBOY STARTUP 946";
const char *b="SEQ DESKTOP PARITY 946";
const char *c="FM1 FACTORY VOICES 8 946";
const char *d="FM HELD NOTE CAPTURE 945";
const char *id="FM-1_946";
static bb_msfa_voice_t bb_voice;
static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    for (b = 0; b < BB_HALF_FRAMES / BB_MSFA_N; b++) {
        if (active) bb_msfa_voice_compute(&bb_voice, bb_msfa_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;
        for (i = 0; i < BB_MSFA_N; i++, pos++) {
            int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;
            out[i] = s;
        }
    }
}
static __attribute__((noinline,used)) void bb_audio_stop(void)
{
    for (i = 0; i < sizeof(bb_voice); i++) ((uint8_t *)&bb_voice)[i] = 0;
}
static uint32_t bb_first_key(uint32_t bits) { return bits; }
static void bb430_silence_input_edges(uint32_t notes)
{
    bb_fm_from_keys(0u);
}
static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SYNTH) {
        bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(0u); bb_fm_from_keys(notes); return;
    }
}
static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,8,86,"27-KEY FM PERFORMANCE",BB_WHITE,1);
}
static void bb430_seq_keys(uint32_t notes){ mono_seq_track(); }
'''


class SourcePatchingTests(unittest.TestCase):
    def test_expected_snapshot_patches(self):
        patched=ns['patch_poly_source'](BASE)
        for term in ['FM-1_947','BBOY STARTUP 947','SEQ DESKTOP PARITY 947',
                     'FM TWO VOICE KEYBED 947','bb47_poly_keys(notes);',
                     'bb47_extra_block[i]','bb47_poly_all_off(notes);',
                     '2-VOICE KEYBED TEST']:
            self.assertIn(term,patched)
        self.assertIn('static void bb430_seq_keys(uint32_t notes){ mono_seq_track(); }',patched)
        self.assertIn('FM1 FACTORY VOICES 8 946',patched)
    def test_cannot_reapply(self):
        patched=ns['patch_poly_source'](BASE)
        with self.assertRaises(SystemExit):ns['patch_poly_source'](patched)
    def test_missing_source_guard_rejected(self):
        with self.assertRaises(SystemExit):ns['patch_poly_source'](BASE.replace('BBOY STARTUP 946','BBOY STARTUP 940'))
    def test_missing_function_anchor_rejected(self):
        with self.assertRaises(SystemExit):ns['patch_poly_source'](BASE.replace('bb430_silence_input_edges','unknown'))
    def test_second_voice_render_serial(self):
        p=ns['patch_poly_source'](BASE)
        self.assertLess(p.index('bb_msfa_voice_compute(&bb_voice, bb_msfa_block)'),
                        p.index('bb_msfa_voice_compute(&bb47_extra_voice, bb47_extra_block)'))
    def test_audio_sum_uses_int64(self):
        p=ns['patch_poly_source'](BASE)
        self.assertIn('(int64_t)bb47_extra_block[i]',p)
    def test_monophonic_sequencer_untouched(self):
        p=ns['patch_poly_source'](BASE)
        self.assertEqual(p.split('static void bb430_seq_keys')[1], BASE.split('static void bb430_seq_keys')[1])
    def test_c_header_compile_and_key_behavior(self):
        c=r'''
#include <stdint.h>
#include <stdio.h>
#define BB_MSFA_N 64
#define BB46_FACTORY_COUNT 8u
#define BB_DX7_VOICE_BANK dummy_bank
static const uint8_t p0[155]={0};
static const uint8_t* const BB46_FACTORY_VCED[8]={p0,p0,p0,p0,p0,p0,p0,p0};
static const uint8_t* const dummy_bank[5]={p0,p0,p0,p0,p0};
static uint8_t bb46_factory_index=0;
static uint8_t bb_patch_index=0;
typedef struct { uint8_t initialised,held,key; } bb_msfa_voice_t;
static bb_msfa_voice_t bb_voice;
static int bb_msfa_voice_active(const bb_msfa_voice_t*v){return v->initialised && v->held;}
static void bb_msfa_voice_init(bb_msfa_voice_t*v,const uint8_t*p,uint8_t key,uint8_t vel){(void)p;(void)vel;v->initialised=1;v->held=1;v->key=key;}
static void bb_msfa_voice_keyup(bb_msfa_voice_t*v){v->held=0;}
static void bb_fm_note_on(uint32_t k){bb_msfa_voice_init(&bb_voice,p0,(uint8_t)(53u+k),100);}
static void bb_fm_note_off_key(uint32_t k){if(bb_voice.held && bb_voice.key==(uint8_t)(53u+k))bb_msfa_voice_keyup(&bb_voice);}
''' + ns['POLY_GLOBALS'] + ns['POLY_HELPERS'] + r'''
int main(void){
  bb47_extra_block[0] = 0;
  bb47_poly_keys((1u<<1)|(1u<<4));
  if(!(bb_voice.held&&bb47_extra_voice.held&&bb_voice.key!=bb47_extra_voice.key))return 1;
  bb47_poly_keys(1u<<4);
  if(bb_voice.held||!bb47_extra_voice.held)return 2;
  bb47_poly_keys((1u<<4)|(1u<<7));
  if(!(bb_voice.held&&bb47_extra_voice.held))return 3;
  bb47_poly_keys((1u<<4)|(1u<<7)|(1u<<9));
  if(bb_voice.key != 60 || bb47_extra_voice.key!=57)return 4;
  bb47_poly_all_off(0);
  if(bb_voice.held||bb47_extra_voice.held)return 5;
  puts("2-voice C model passed");return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/'model.c'
            path.write_text(c)
            proc=subprocess.run(['cc','-std=c11','-Wall','-Werror',str(path),'-o',str(path.with_suffix(''))],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(path.with_suffix(''))],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

if __name__=='__main__':unittest.main()
