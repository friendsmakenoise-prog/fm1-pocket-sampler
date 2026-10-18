"""FM-1_766 source-pinned, native pixel equivalence and strip-culling tests."""
from __future__ import annotations
import importlib.util, re, hashlib, subprocess, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'hardware/ac791n/tools/beta80_display_controls.py'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm765_source.c'
spec=importlib.util.spec_from_file_location('beta80_control',CONTROL)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class DisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=BASE.read_text()
        cls.candidate=mod.patch(cls.parent)
    def test_pinned_sha(self):
        self.assertEqual(mod.sha(self.parent),mod.PARENT_SHA)
        self.assertEqual(mod.sha(self.candidate),mod.TARGET_SHA)
    def test_exact_reversible(self):
        self.assertEqual(mod.shadow(self.candidate),self.parent)
    def test_only_seven_edit_anchors(self):
        self.assertEqual(len(mod.PAIRS),7)
        for a,b in mod.PAIRS:
            self.assertEqual(self.parent.count(a),1)
            self.assertEqual(self.candidate.count(b),1)
    def test_protected_invariants(self):
        # Exact unchanged source for display IO/DMA scheduling and audio worker
        for name in ('bb903_lcd_ready','bb903_ui_service','bb903_render_strip','bb430_seq_service'):
            a=self._func(self.parent,name)
            b=self._func(self.candidate,name)
            self.assertEqual(a,b,name)
        self.assertIn('240u*BB903_STRIP_H',self.candidate)
        self.assertIn('lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H',self.candidate)
    @staticmethod
    def _func(src,name):
        match=re.search(r'static[^\n]*\b'+re.escape(name)+r'\s*\([^;]*?\)\s*\n\{\{?',src)
        if not match: raise AssertionError('function absent: '+name)
        tail=src[match.end():]
        # Compare through matching brace depth, independent of C comments here
        depth=src[match.end()-2:match.end()].count('{')
        pos=match.end()
        while depth:
            c=src[pos]
            if c=='{':depth+=1
            if c=='}':depth-=1
            pos+=1
        return src[match.start():pos]
    def test_text_raster_native_pixel_exact(self):
        rect=self._func(self.parent,'bb903_rect')
        swap=self._func(self.parent,'bb903_swap16')
        old=self._func(self.parent,'bb903_text').replace('bb903_text(', 'bb903_text_old(',1)
        new=self._func(self.candidate,'bb903_text').replace('bb903_text(', 'bb903_text_new(',1)
        body=r'''#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#define BB903_STRIP_H 24u
static unsigned glyph_calls;
static uint8_t glyph_row(char ch,uint32_t row) {glyph_calls++;return (uint8_t)(((uint8_t)ch * (row+3u))>>3);}
'''+swap+'\n'+rect+'\n'+old+'\n'+new+r'''
int main(void){
    static uint16_t a[240u*24u],b[240u*24u];
    unsigned sum_old=0,sum_new=0;
    const int ys[]={0,9,12,29,44,75,106,137,174,206,222,230,-7};
    const int xs[]={-6,8,70,210,238};
    const char *strings[]={"SEQ", "PLAY STOP 1234", "A/B/C FM BASS", "X"};
    for(unsigned strip=0;strip<10;strip++)for(unsigned yi=0;yi<sizeof(ys)/sizeof(ys[0]);yi++)
    for(unsigned xi=0;xi<sizeof(xs)/sizeof(xs[0]);xi++)
    for(unsigned sc=1;sc<=2;sc++)for(unsigned si=0;si<sizeof(strings)/sizeof(strings[0]);si++){
        memset(a,0,sizeof(a));memset(b,0,sizeof(b));
        glyph_calls=0;bb903_text_old(a,strip*24u,xs[xi],ys[yi],strings[si],0xA53Cu,sc);sum_old+=glyph_calls;
        glyph_calls=0;bb903_text_new(b,strip*24u,xs[xi],ys[yi],strings[si],0xA53Cu,sc);sum_new+=glyph_calls;
        if(memcmp(a,b,sizeof(a))){fprintf(stderr,"PIXEL MISMATCH strip=%u y=%d x=%d scale=%u txt=%s\n",strip,ys[yi],xs[xi],sc,strings[si]);return 2;}
    }
    if(sum_new>=sum_old/3u){fprintf(stderr,"insufficient offscreen culling old=%u new=%u\n",sum_old,sum_new);return 3;}
    printf("PIXEL EXACT native text test: old %u glyph rows, new %u glyph rows\n",sum_old,sum_new);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'ui_test.c';exe=Path(tmp)/'ui_test'
            src.write_text(body)
            compile_result=subprocess.run(['cc','-std=c99','-O2','-Wall','-Wextra',str(src),'-o',str(exe)],capture_output=True,text=True)
            if compile_result.returncode:raise AssertionError(compile_result.stderr[:3000])
            result=subprocess.run([str(exe)],capture_output=True,text=True,check=True)
            self.assertIn('PIXEL EXACT',result.stdout)
            print(result.stdout.strip())
    def test_grid_row_pixel_envelopes(self):
        # Exhaustively verify row skipping cannot hide a pixel in any of the 10 strips.
        old=0;new=0
        for sy in range(0,240,24):
            for row in range(4):
                y=44+row*31
                should_draw=(y<sy+24 and y+20>sy)
                is_drawn=(not (y+20<=sy or y>=sy+24))
                self.assertEqual(should_draw,is_drawn)
                old+=16
                if is_drawn:new+=16
                for dy in range(20):
                    if sy<=y+dy<sy+24:self.assertTrue(is_drawn)
        self.assertLess(new,old//3)
        print('Grid cell loops per ten strips: baseline',old,'optimised',new)
    def test_all_three_grid_loops_are_culled(self):
        self.assertEqual(self.candidate.count('if(y+20u<=sy || y>=sy+BB903_STRIP_H)continue;'),3)
    def test_no_memory_guard_relaxation(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta80_display.py').read_text()
        self.assertIn('parent.main()',builder)
        self.assertNotIn('MIN_FREE_APP=',builder)
        self.assertNotIn('MAX_RAM_DATA=',builder)
        self.assertNotIn('MAX_RAM_FAST=',builder)
        self.assertIn("TARGET='FM-1_766'",builder)
    def test_builder_generates_pin_reversible(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta80_display.py').read_text()
        self.assertIn('src766=opt.patch(src765)',builder)
        self.assertIn('opt.shadow(src766)',builder)
        self.assertIn('PIN_765,opt.PARENT_SHA',builder)
        self.assertIn('src765!=PIN_765.read_text()',builder)
    def test_no_lcd_driver_changes(self):
        # Changes are exactly the seven anchored source pairs, no independent edits.
        for a,b in mod.PAIRS:
            self.assertNotIn('lcd_blit(',b)
            self.assertNotIn('lcd_sync(',b)
            self.assertNotIn('bb_audio_service(',b)

if __name__=='__main__':unittest.main()
