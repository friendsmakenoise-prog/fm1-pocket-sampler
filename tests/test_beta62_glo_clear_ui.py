"""B-Boy Beta6.2 isolated native-C and source-overlay safety regression tests."""
import ast
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta62.py'
WRAPPER=ROOT/'scripts/build-hardware-beta62-macos.sh'

def raw_constant(name):
    tree=ast.parse(BUILDER.read_text())
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('no constant '+name)

def compile_and_run(code):
    cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
    if not cc:raise unittest.SkipTest('native C compiler unavailable')
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'test.c';exe=Path(tmp)/'test'
        src.write_text(code)
        c=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-variable',str(src),'-o',str(exe)],capture_output=True,text=True)
        if c.returncode:raise AssertionError('C COMPILE FAILED:\n'+c.stderr)
        p=subprocess.run([str(exe)],capture_output=True,text=True)
        if p.returncode:raise AssertionError('NATIVE C TEST FAILED:\n'+p.stdout+'\n'+p.stderr)

class Beta62Tests(unittest.TestCase):
    def test_native_clear_pad_and_all_kit_during_playback(self):
        state=raw_constant('CLEAR_STATE');helpers=raw_constant('CLEAR_HELPER');bar=raw_constant('CLEAR_BAR')
        code=r'''#include <stdint.h>
#include <assert.h>
#define BB430_TRACK_DR 4u
#define BB440_TOOL_HALF 0u
#define BB440_TOOL_DOUBLE 1u
#define BB50_TOOL_CLEAR 2u
#define BB440_INFO_MASK 0x0381u
#define BB430_SEQ_GRID_MASK 0x003fu
#define BB52_PADS 16u
#define BB52_TICKS_BAR 384u
static uint8_t bb430_seq_track=BB430_TRACK_DR;
static uint8_t bb440_tool,bb430_seq_running=1u,bb440_countin_active;
static uint8_t bb440_recording_active,bb440_tools_open=1u;
static uint8_t bb62_resize_pending,bb52_selected_pad=7u,bb52_count[16u],bb52_saved[16u];
static uint32_t snapshots,clear_all,grid_updates,other_tools;
static void bb431_seq_mark(uint16_t mask){(void)mask;grid_updates++;}
static void bb440_capture_undo(uint32_t t){assert(t==BB430_TRACK_DR);snapshots++;for(uint32_t i=0;i<16;i++)bb52_saved[i]=bb52_count[i];}
static void bb440_clear_track(uint32_t t){assert(t==BB430_TRACK_DR);clear_all++;for(uint32_t i=0;i<16;i++)bb52_count[i]=0u;}
static void bb440_half_double(uint32_t tool){(void)tool;other_tools++;}
'''+state+'\n'+helpers+'\n'+bar+r'''
int main(void){
    bb52_count[7]=4u;bb52_count[2]=6u;bb440_tool=BB63_TOOL_CLEAR_PAD;
    bb63_execute_tools();assert(bb63_clear_confirm==1u && bb52_count[7]==4u);
    bb63_execute_tools();assert(bb63_clear_pending==1u && bb63_clear_pending_pad==7u);
    for(uint32_t t=1u;t<384u;t++)bb63_apply_drum_clear(t);
    assert(bb52_count[7]==4u && snapshots==0u);
    bb52_selected_pad=2u; /* selection after queue must not move target */
    bb63_apply_drum_clear(384u);
    assert(bb52_count[7]==0u && bb52_count[2]==6u && snapshots==1u);
    assert(bb52_saved[7]==4u && bb52_saved[2]==6u);
    bb52_count[7]=3u;bb440_tools_open=1u;bb440_tool=BB50_TOOL_CLEAR;
    bb63_execute_tools();assert(bb63_clear_confirm==1u);
    bb63_execute_tools();assert(bb63_clear_pending==2u);
    bb63_apply_drum_clear(768u);
    assert(bb52_count[7]==0u && bb52_count[2]==0u && clear_all==1u);
    assert(snapshots==2u && bb52_saved[7]==3u && bb52_saved[2]==6u);
    bb430_seq_running=0u;bb52_count[7]=1u;bb52_count[2]=5u;
    bb440_tool=BB63_TOOL_CLEAR_PAD;bb52_selected_pad=7u;
    bb63_execute_tools();bb63_execute_tools();
    assert(bb52_count[7]==0u && bb52_count[2]==5u && bb63_clear_pending==0u);
    assert(snapshots==3u);
    bb440_tool=BB50_TOOL_CLEAR;bb52_count[7]=2u;
    bb63_execute_tools();bb63_execute_tools();assert(bb52_count[7]==0u && bb52_count[2]==0u);
    bb430_seq_running=1u;bb440_tool=BB440_TOOL_DOUBLE;bb52_count[7]=4u;
    bb63_execute_tools();assert(other_tools==1u && bb63_clear_pending==0u);
    bb440_tool=BB63_TOOL_CLEAR_PAD;bb52_selected_pad=7u;
    bb63_execute_tools();bb52_selected_pad=2u;
    bb63_execute_tools();assert(bb63_clear_pending==0u && bb63_clear_confirm==1u);
    return 0;
}
'''
        compile_and_run(code)

    def test_previous_audio_dsp_remains_protected(self):
        s=BUILDER.read_text()
        for anchor in ('b58.RENDER_SIG','b58.ALLOC_SIG','b58.PRIOR_SIG','b58.AUDIO_STOP',
            'b62.ARP_TICK','b62.CHORD_MAP','b62.CHORD_REC','b62.STEP','b62.POLY',
            'if func(src,sig)!=saved:','b591.require_current_lcd_guard(src)',
            "b62.validate_source(src)"):
            self.assertIn(anchor,s)
        self.assertIn('bb63_apply_drum_clear(tick);\\n    bb62_apply_drum_resize(tick);',s)
        self.assertIn('if((tick%BB52_TICKS_BAR)!=0u)return;',raw_constant('CLEAR_BAR'))

    def test_tool_menu_distinguishes_pad_vs_all_lanes(self):
        s=BUILDER.read_text()
        self.assertIn('options=t==BB430_TRACK_DR?4:3;',s)
        self.assertIn('BB63_TOOL_CLEAR_PAD 3u',raw_constant('CLEAR_STATE'))
        self.assertIn('bb52_count[pad]=0u;',raw_constant('CLEAR_HELPER'))
        self.assertIn('bb440_clear_track(BB430_TRACK_DR);',raw_constant('CLEAR_HELPER'))
        self.assertIn('bb63_clear_confirm=1u;',raw_constant('CLEAR_HELPER'))
        self.assertIn('bb62_resize_pending=0u;',raw_constant('CLEAR_HELPER'))
        self.assertIn('"CLEAR KIT"',s);self.assertIn('"CLEAR PAD"',s)
        self.assertIn('"FM 6 NOTES"',s)
        self.assertIn('"128 PRESETS / 6 FM VOICES"',s)
        self.assertIn('"DR SEQ"',s)
        self.assertTrue(WRAPPER.is_file())
        self.assertIn('build_beta62.py',WRAPPER.read_text())

    def test_drum_renderer_uses_early_clear_constant_and_compiles(self):
        # The inherited BB50_TOOL_CLEAR macro appears after bb52_render in
        # generated C. Test the actual injected label expression without it.
        tree=ast.parse(BUILDER.read_text())
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source')
        calls=[n for n in ast.walk(patch) if isinstance(n,ast.Call) and
               isinstance(n.func,ast.Name) and n.func.id=='edit' and
               len(n.args)==5 and isinstance(n.args[1],ast.Name) and
               n.args[1].id=='DRUM_UI' and
               isinstance(n.args[-1],ast.Constant) and
               n.args[-1].value=='GLO tool label matches executable option']
        self.assertEqual(len(calls),1)
        expr=ast.literal_eval(calls[0].args[3])
        self.assertIn('BB63_TOOL_CLEAR_KIT',expr)
        self.assertNotIn('BB50_TOOL_CLEAR',expr)
        state=raw_constant('CLEAR_STATE')
        self.assertIn('#define BB63_TOOL_CLEAR_KIT 2u',state)
        c_state='\n'.join(line for line in state.splitlines() if not line.startswith('static void bb63_'))
        code='''#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB440_TOOL_HALF 0u
#define BB440_TOOL_DOUBLE 1u
static uint8_t bb440_tool;
'''+c_state+'''
int main(void){
    static const char *const expected[]={"HALF","DOUBLE","CLEAR KIT","CLEAR PAD"};
    for(unsigned i=0;i<4;i++){
        bb440_tool=(uint8_t)i;
        const char *label='''+expr+''';
        assert(strcmp(label,expected[i])==0);
    }
    return 0;
}
'''
        compile_and_run(code)

    def test_legacy_poly_caption_is_one_byte_only(self):
        # Extract just the pure correction helper without importing the Mac
        # JieLi builder chain. This runs against the exact old binary caption.
        tree=ast.parse(BUILDER.read_text())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='fix_legacy_poly_caption')
        m=ast.Module(body=[fn],type_ignores=[])
        env={};exec(compile(m,str(BUILDER),'exec'),env)
        rewrite=env['fix_legacy_poly_caption']
        old=b'\x00MONO 1 NOTE\x00POLY 2 NOTES\x00SEQ TOOLS\x00'
        updated=rewrite(old)
        self.assertEqual(len(old),len(updated))
        self.assertEqual(sum(a!=b for a,b in zip(old,updated)),1)
        self.assertIn(b'POLY 6 NOTES',updated)
        self.assertEqual(rewrite(updated),updated)
        with self.assertRaises(SystemExit):rewrite(old+old)
        with self.assertRaises(SystemExit):rewrite(b'NO SUCH CAPTION')

    def test_link_gate_and_flash_safety_not_relaxed(self):
        s=BUILDER.read_text()
        self.assertIn("v==b'FM-1_967'",s)
        self.assertIn("const[i]=b'FM-1_968'",s)
        self.assertIn("b'FM-1_967' in app",s)
        self.assertIn('STOCK_SHA256',s)
        self.assertIn('base.base.patch_stock_fwsc(raw,app,PRODUCT)',s)
        self.assertIn('b\'DR GLO CLEAR UI CLEAN 968\'',s)
        self.assertIn('CANDIDATE ONLY',s)

if __name__=='__main__':unittest.main()
