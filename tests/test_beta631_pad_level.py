"""Beta 6.3.1: strict patch scopes and native C pad-gain behaviour."""
import ast
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/tools/build_beta631.py'
SCRIPT=ROOT/'scripts/build-hardware-beta631-macos.sh'

def source_literal(key):
    tree=ast.parse(P.read_text())
    for node in tree.body:
        if isinstance(node,ast.Assign):
            if any(isinstance(t,ast.Name) and t.id==key for t in node.targets):
                return ast.literal_eval(node.value)
    raise AssertionError('Missing '+key)

def native(source):
    cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
    if not cc:raise unittest.SkipTest('native compiler unavailable')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'test.c';bin=Path(td)/'test';p.write_text(source)
        c=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-function',
                          '-Wno-unused-variable',str(p),'-o',str(bin)],capture_output=True,text=True)
        if c.returncode:raise AssertionError('native compile error\n'+c.stderr)
        r=subprocess.run([str(bin)],capture_output=True,text=True)
        if r.returncode:raise AssertionError('native assertion failed\n'+r.stdout+'\n'+r.stderr)

class Beta631Tests(unittest.TestCase):
    def test_pad_levels_native(self):
        src='''#include <stdint.h>\n#include <assert.h>\n#define BB_SAMPLE_PAD_COUNT 16u\n'''+source_literal('PAD_GLOBALS')+'''
static uint32_t volume(uint32_t pad,uint32_t vel){
 int32_t gain_q15=32767;
 gain_q15=(int32_t)(((int64_t)gain_q15*(int64_t)vel)/127);
'''+source_literal('GAIN_EXPR')+'''
 return (uint32_t)gain_q15;
}
int main(void){
 uint32_t p;
 for(p=0;p<16;p++){assert(bb631_pad_level[p]==100);assert(bb631_pad_gain_q8[p]==256);}
 uint32_t stock=volume(0,127);
 assert(stock==32767 && volume(15,127)==stock);
 bb631_set_pad_level(7,-25); /* 50% */
 assert(bb631_pad_level[7]==50 && bb631_pad_gain_q8[7]==128);
 assert(volume(7,127)>=16380 && volume(7,127)<=16390);
 assert(volume(0,127)==stock && volume(15,127)==stock);
 assert(volume(7,64)<volume(7,127));
 bb631_set_pad_level(7,-100);assert(bb631_pad_level[7]==0 && volume(7,127)==0);
 bb631_set_pad_level(7,900);assert(bb631_pad_level[7]==100 && volume(7,127)==stock);
 bb631_set_pad_level(16,-10);assert(volume(0,127)==stock);
 bb631_set_pad_level(0,-1);assert(bb631_pad_level[0]==98);
 return 0;
}
'''
        native(src)

    def test_K4_branch_compiles_with_original_else(self):
        # Compile the inserted if/else-if together with the inherited else.
        code = '''#include <stdint.h>
#define BB_SAMPLE_PAD_COUNT 16u
#define BB430_TRACK_DR 4u
#define BB430_TRACK_FM 3u
#define BB440_INFO_MASK 1u
static uint32_t bb52_selected_pad,calls,bb440_entry_velocity,bb440_fm_note_edit;
static void bb431_seq_mark(uint32_t m){calls+=m;}
static void bb440_fm_gate_nudge(int32_t m){calls+=(uint32_t)m;}
'''+source_literal('PAD_GLOBALS')+'''
static void control(uint32_t t,int32_t k4){
 if(k4){
'''+source_literal('K4_OVERRIDE')+'''
 else {
    int32_t v=(int32_t)bb440_entry_velocity+k4*4;
    if(v<1)v=1;
    if(v>127)v=127;
    bb440_entry_velocity=(uint32_t)v;bb431_seq_mark(BB440_INFO_MASK);
 }
 }
}
int main(void){
  bb52_selected_pad=7u;bb440_entry_velocity=70u;
  control(BB430_TRACK_DR,-15);if(bb631_pad_level[7]!=70u)return 1;
  if(bb440_entry_velocity!=70u)return 2;
  control(BB430_TRACK_FM,2);if(bb440_entry_velocity!=78u)return 3;
  bb440_fm_note_edit=1u;control(BB430_TRACK_FM,3);
  if(bb440_entry_velocity!=78u)return 4;
  return 0;
}
'''
        native(code)

    def test_K4_and_drums_source_guards(self):
        s=P.read_text()
        self.assertIn("src=edit(src,SEQ_CTL",s)
        self.assertIn('if(t==BB430_TRACK_DR){',source_literal('K4_OVERRIDE'))
        self.assertIn('bb631_set_pad_level((uint32_t)bb52_selected_pad,k4)',source_literal('K4_OVERRIDE'))
        self.assertIn('bb440_fm_gate_nudge(k4)',source_literal('K4_OVERRIDE'))
        self.assertIn('bb52_pad_velocity[pad]',s)  # original dynamics preserved
        self.assertIn('bb631_pad_gain_q8[pad]',source_literal('GAIN_EXPR'))
        self.assertIn('BB_SAMPLE_PAD_COUNT==16u',source_literal('PAD_GLOBALS'))
        self.assertIn('"K1 BAR K2 STEP K3 BPM K4 LVL"',s)
        self.assertIn('"VEL",BB_DIM,1',s)  # exact, old label replaced
        self.assertIn('src=edit(src,DRUM_UI',s)
        self.assertIn('if func(src,sig)!=old:',s)
        self.assertIn("'static void bb64_input_scan(void)'",s)

    def test_battery_position_not_transport(self):
        t=source_literal('BATTERY_RENDER')
        self.assertIn('bb903_rect(px,sy,196,212,30,1,BB_DIM)',t)
        self.assertIn('bb903_rect(px,sy,226,215,3,6,BB_DIM)',t)
        self.assertIn('bb64_batt_valid',t)
        self.assertNotIn(',120,11,30,1,',t)
        # Text baseline on Home left ends before x 173; right battery y 212-224.
        self.assertIn('bb903_text(px,sy,173,214,"BAT"',t)
        self.assertIn('src=edit(src,HOME,OLD_BATTERY_RENDER.rstrip()',P.read_text())

    def test_identity_and_build_contract(self):
        s=P.read_text()
        self.assertIn("PRODUCT='FM-1_970'",s)
        self.assertIn('build_beta63.py',s)
        self.assertIn('b63.b63.fix_legacy_poly_caption(app)',s)
        self.assertIn('base.base.patch_stock_fwsc(raw,app,PRODUCT)',s)
        self.assertIn('FM1_BBoy_Hardware_Beta631.fwsc',s)
        self.assertIn('Beta631_Preflight.txt',s)
        self.assertIn('Beta631_Build_Report.txt',s)
        self.assertIn('b63.b591.require_current_lcd_guard(src)',s)
        self.assertIn('build_beta631.py',SCRIPT.read_text())
        self.assertNotIn('fm1_irq_attach(',s)
        self.assertNotIn('fm1_timer5_start(',s)

if __name__=='__main__':unittest.main()
