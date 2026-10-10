"""Regression for the *real* Beta 4.4 open-SEQ prologue, not Beta 4.3.

Extracts the final source patcher's function with AST and runs it against a
faithful Beta 4.4-style body without importing the incomplete local build chain.
"""
from __future__ import annotations
import ast
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta641.py'
SEQ_OPEN='static void bb430_open_seq(uint32_t notes)'
ORIGINAL=r'''static void bb430_open_seq(uint32_t notes)
{
    uint8_t old_track=bb430_seq_track;
    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) return;
    if (bb430_page==BB430_PAGE_SEQ) {
        bb430_page=bb430_seq_return_page;
    } else {
        bb430_seq_return_page=bb430_page;
        if (!bb430_seq_running && old_track!=bb430_seq_track)
            bb440_rec_mode=0u;
        bb430_page=BB430_PAGE_SEQ;
    }
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}
'''


def real_patcher():
    src=P.read_text();tree=ast.parse(src)
    f=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
           and n.name=='patch_bass_open_seq')
    code=ast.get_source_segment(src,f)
    def real_func(src,sig):
        assert src.count(sig)==1
        start=src.index(sig);o=src.index('{',start)
        depth=0
        for i in range(o,len(src)):
            if src[i]=='{':depth+=1
            if src[i]=='}':
                depth-=1
                if depth==0:return src[start:i+1]
        raise AssertionError('unclosed')
    def real_once(src,old,new,why):
        assert src.count(old)==1,why
        return src.replace(old,new,1)
    ns={'func':real_func,'once':real_once,'SEQ_OPEN':SEQ_OPEN}
    exec(compile(code,'<real-beta641-patch-open-seq>','exec'),ns)
    return ns['patch_bass_open_seq']

class BassOpenSeqRegression(unittest.TestCase):
    def test_inherited_beta44_preheader_is_supported(self):
        p=real_patcher()
        updated=p(ORIGINAL)
        self.assertIn('uint8_t old_track=bb430_seq_track;',updated)
        self.assertIn('if (bb430_page==BB430_PAGE_SEQ)',updated)
        self.assertEqual(updated.count('bb430_silence_input_edges(notes);'),1)
        self.assertLess(updated.index('if(bb430_page==BB65_PAGE_BASS)'),
                        updated.index('uint8_t old_track='))
        self.assertEqual(updated.count('bb430_mark_page();return;'),2)

    def test_unexpected_original_navigation_is_rejected(self):
        p=real_patcher()
        bad=ORIGINAL.replace('uint8_t old_track=bb430_seq_track;',
                             'uint8_t old_track=0u;')
        with self.assertRaisesRegex(SystemExit,'inherited open-SEQ changed'):
            p(bad)

    def test_actual_patched_open_seq_compiles_and_routes(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if cc is None:self.skipTest('no C compiler')
        updated=real_patcher()(ORIGINAL)
        prefix='''#include <stdint.h>
#define BB430_PAGE_HOME 0u
#define BB430_PAGE_MIXER 4u
#define BB430_PAGE_SEQ 5u
#define BB65_PAGE_BASS 6u
#define BB65_PAGE_BASS_SEQ 7u
static uint8_t bb430_seq_track,bb430_page,bb430_seq_return_page;
static uint8_t bb440_rec_mode;
static uint32_t bb430_seq_running,dirty,silence;
static uint32_t bb65_prev_held;
static void bb430_mark_page(void){dirty++;}
static void bb430_silence_input_edges(uint32_t n){(void)n;silence++;}
'''
        main='''\nint main(void){
  bb430_page=BB65_PAGE_BASS;bb430_open_seq(7);
  if(bb430_page!=BB65_PAGE_BASS_SEQ || dirty!=1 || bb65_prev_held!=7)return 1;
  bb430_open_seq(3);
  if(bb430_page!=BB65_PAGE_BASS || dirty!=2 || bb65_prev_held!=3)return 2;
  bb430_page=2;bb430_open_seq(5);
  if(bb430_page!=BB430_PAGE_SEQ || silence!=1)return 3;
  bb430_open_seq(0);
  if(bb430_page!=2 || silence!=2)return 4;
  return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'nav.c';exe=Path(tmp)/'nav';p.write_text(prefix+updated+main)
            r=subprocess.run([cc,'-std=c11','-Wall','-Werror',str(p),'-o',str(exe)],
                             capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)

if __name__=='__main__': unittest.main()
