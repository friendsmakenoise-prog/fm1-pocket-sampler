"""Beta5.6 fail-closed source transformations and compiled 4-voice chord mapping.

Only stdlib and C compiler; C harness exercises exact helper compiled into
beta56 builder. Tests never need stock firmware, toolchain or device access.
"""
from __future__ import annotations
import ast
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / 'hardware/ac791n/tools/build_beta56.py'


def brace_end(text: str, op: int) -> int:
    depth = 0
    for i in range(op, len(text)):
        if text[i] == '{': depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0: return i
    raise AssertionError('unmatched fixture C braces')


def functions():
    tree = ast.parse(BUILDER.read_text())
    names = ('replace_one', 'definition_bounds', 'edit_c_function', '_c_function',
             'live_chord_overlay', 'validate_source', 'patch_source')
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(nodes) == len(names)
    constants = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in ('FOUR_LOWEST', 'MARKER_PROMOTION'):
                constants[n.targets[0].id] = ast.literal_eval(n.value)
    fake = types.SimpleNamespace(validate_source=lambda s: (
        None if '"BBOY STARTUP 959"' in s and '"FM FOUR VOICE SAFE DSP 959"' in s
        else (_ for _ in ()).throw(SystemExit('STOP: not the validated 5.5 source'))
    ))
    ns = {'base': types.SimpleNamespace(_find_matching_brace=brace_end), 'b55': fake}
    ns.update(constants)
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), str(BUILDER), 'exec'), ns)
    return ns


def fixture():
    parts = ['''
static const char a[]="BBOY STARTUP 959";
static const char b[]="SEQ DESKTOP PARITY 959";
static const char c[]="FM PERFORMANCE CHORD ARP 959";
static const char d[]="FM VOICE PRIORITY CLEAR 959";
static const char e[]="FM FOUR VOICE SAFE DSP 959";
static const char f[]="FM FACTORY 128 VOICES 958";
static const char g[]="BB01 SIXTEEN DRUMS 956";
static const char h[]="MIXER REAL FIVE BUS 956";
static const char id[]="BETA 4.3.2 FM-1_959";
#define BB55_POLY_VOICES 4u
#define BB49_NOTES 27u
static uint32_t bb49_two_lowest(uint32_t mask){uint32_t k,count=0u,result=0u;for(k=0u;k<27u;k++)if(mask&(1u<<k)){result|=1u<<k;if(++count==2u)break;}return result;}
static uint32_t bb49_chord_pool(uint32_t physical){return physical;}
/* Inherited Beta4.9 declares this exact signature early, then defines it
   later. FIX1 must distinguish the forward declaration from the body. */
static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical);
static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)
{
  if(bb49_mode==3u)return 0;
  if(bb49_mode==0u)return physical;
  if(bb49_mode==2u)return bb49_two_lowest(bb49_chord_pool(physical));
  return physical;
}
static void bb49_capture_chord(uint32_t physical){
 uint32_t i=0u,root=0u,count=0u;
 for(i=0u;i<BB49_NOTES;i++)if(physical&(1u<<i)){
     if(count<6u)bb49_user_intervals[count++]=(int8_t)(i-root);
 }
}
static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step){
  (void)allow_step;
  mapped=bb49_two_lowest(bb49_chord_pool(physical));
  bb48_record_release(mapped);
}
static void bb49_render_perf(uint16_t *px,uint32_t sy){
  bb903_text(px,sy,8u,201u,"HOLD 2 KEYS + SEL USER",BB_GREEN,1);
  bb903_text(px,sy,8u,220u,"ARP CLOSE - 2 VOICE LIMIT",BB_DIM,1);
}
static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes){ bb55_key[0]=255u; }
static __attribute__((noinline,used)) void bb_fm_render(int32_t *out){
  int64_t sum=0;int32_t master=0;
  int32_t s=bb53_gain_i32((int32_t)sum,3u);
  s=bb_sample_mix_one(s);
  s=bb440_click_mix_one(s);
  s=bb_chop_mix_one(s);
  s=bb40_preview_mix_one(s);
  s=(int32_t)(((int64_t)s*(int64_t)master)>>12);
  s=bb_clip24(s);
  out[0]=s;
}
''']
    return '\n'.join(parts)


class Beta56ChordTests(unittest.TestCase):
    def test_four_note_live_map_and_untouched_record_engine(self):
        n = functions(); src = fixture(); out = n['patch_source'](src)
        self.assertIn('FM USER CHORD FOUR 960', out)
        self.assertIn('FM-1_960', out)
        self.assertNotIn('FM-1_959', out)
        for sig in ('static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)',
                    'static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)',
                    'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'):
            self.assertEqual(n['_c_function'](src, sig), n['_c_function'](out, sig))
        live = n['_c_function'](out, 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)')
        self.assertIn('bb56_four_lowest(bb49_chord_pool(physical))', live)
        self.assertNotIn('bb49_two_lowest(', live)
        self.assertIn('if(count<4u)', out)
        self.assertIn('CHORD 4 VOICE / SEQ REC 2', out)

    def test_prototype_and_definition_use_real_body_as_insertion_anchor(self):
        ns = functions(); src = fixture()
        sig = 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)'
        self.assertEqual(src.count(sig), 2)  # real 4.9: prototype and definition
        original = ns['_c_function'](src, sig)
        self.assertIn('bb49_two_lowest(bb49_chord_pool(physical))', original)
        out = ns['patch_source'](src)
        self.assertEqual(out.count(sig), 2)
        self.assertEqual(out.count('static uint32_t bb56_four_lowest(uint32_t mask)'), 1)
        self.assertLess(out.index('static uint32_t bb56_four_lowest(uint32_t mask)'),
                        out.index(sig + '\n{'))
        self.assertIn('bb56_four_lowest(bb49_chord_pool(physical))', ns['_c_function'](out, sig))

    def test_fail_closed_duplicate_real_implementation(self):
        src = fixture()
        sig = 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)'
        duplicate = sig + '\n{ return physical; }\n'
        with self.assertRaises(SystemExit):
            functions()['patch_source'](src + duplicate)

    def test_fail_closed_broken_forward_declaration_context(self):
        src = fixture()
        sig = 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical);'
        with self.assertRaises(SystemExit):
            functions()['patch_source'](src.replace(sig, sig[:-1] + ' xyz;', 1))

    def test_fail_closed_unknown_capture_block(self):
        with self.assertRaises(SystemExit):
            functions()['patch_source'](fixture().replace('if(count<6u)', 'if(count<5u)'))

    def test_fail_closed_unknown_live_route(self):
        with self.assertRaises(SystemExit):
            functions()['patch_source'](fixture().replace(
                'if(bb49_mode==2u)return bb49_two_lowest(',
                'if(bb49_mode==2u)return bb49_something_else('))

    def test_refuses_reapply_to_new_version(self):
        ns = functions(); updated = ns['patch_source'](fixture())
        with self.assertRaises(SystemExit): ns['patch_source'](updated)

    def test_native_27_key_four_slot_bounds(self):
        cc = shutil.which('clang') or shutil.which('cc')
        if not cc: self.skipTest('native C compiler unavailable')
        helper = functions()['FOUR_LOWEST']
        prog = '''#include <stdint.h>\n#include <assert.h>\n#define BB49_NOTES 27u\n''' + helper + r'''
int main(void){
 assert(bb56_four_lowest(0u)==0u);
 assert(bb56_four_lowest((1u<<0)|(1u<<2)|(1u<<5)|(1u<<11))==((1u<<0)|(1u<<2)|(1u<<5)|(1u<<11)));
 assert(bb56_four_lowest(0x07ffffffu)==0x0fu);
 assert(bb56_four_lowest((1u<<12)|(1u<<13)|(1u<<14)|(1u<<15)|(1u<<26))==((1u<<12)|(1u<<13)|(1u<<14)|(1u<<15)));
 assert(bb56_four_lowest(1u<<26)==(1u<<26));
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / 'chord.c'; exe = Path(d) / 'chord'; c.write_text(prog)
            cmd = [cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-fsanitize=undefined', str(c), '-o', str(exe)]
            build = subprocess.run(cmd, text=True, capture_output=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stdout+run.stderr)

    def test_safety_checks_persist_in_builder(self):
        code = BUILDER.read_text()
        for gate in ('b55.validate_source(src)', 'base.SEED[\'materialise_beta43\']',
                     'b55.MIN_FREE_APP', 'MAX_RAM_DATA', 'MAX_RAM_FAST',
                     "len(b53._encoded53) != 16", "app.count(hit['coded']) != 1",
                     'base.base.patch_stock_fwsc(raw, app, PRODUCT)',
                     "b'FM USER CHORD FOUR 960'", "bb49_chord_record_route"):
            self.assertIn(gate, code)


if __name__ == '__main__':
    unittest.main()
