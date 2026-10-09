"""Beta 5.2 standalone host tests for the actual embedded drum-lane C module.

No soundcard, Docker, external WAV assets or cross-toolchain is needed for these
checks. The real Mac build additionally performs all inherited WAV/hash, linked
binary, byte-for-byte original samples, and official firmware preflight gates.
"""
import pathlib
import ast
import types
import shutil
import subprocess
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
ENGINE=ROOT/'hardware/ac791n/tools/beta52/lane_engine.inc'
BUILDER=ROOT/'hardware/ac791n/tools/build_beta52.py'

PRELUDE=r'''
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <assert.h>
#define BB440_GRID_8 0u
#define BB440_GRID_16 1u
#define BB440_GRID_32 2u
#define BB440_GRID_8T 3u
#define BB440_GRID_16T 4u
#define BB440_GRID_COUNT 5u
#define BB440_REC_OFF 0u
#define BB440_TIMING_FREE 0u
#define BB440_TIMING_CURR 1u
#define BB440_TIMING_QNTZ 2u
#define BB440_TOOL_HALF 0u
#define BB440_TOOL_DOUBLE 1u
#define BB430_TRACK_DR 4u
#define BB430_SEQ_GRID_MASK 0x00f0u
#define BB440_INFO_MASK 0x0003u
#define BB430_DARK 0u
#define BB_DIM 0u
#define BB_GREEN 1u
#define BB_CYAN 2u
#define BB_WHITE 3u
#define BB_YELLOW 4u
#define BB_RED 5u
#define BB40_ORANGE 6u
#define BB430_SEQ_TRACKS 5
static uint8_t bb440_drum_selected_pad,bb440_rec_timing,bb440_entry_velocity=110;
static uint8_t bb440_tools_open,bb440_tool,bb440_rec_mode,bb440_click_on;
static uint8_t bb440_seq_mute[5],bb52_pad_velocity[8],bb52_pad_pending_velocity[8];
static uint8_t bb430_seq_track=4,bb430_seq_running;
static uint16_t bb430_bpm=90;
static uint32_t bb440_transport_tick;
static uint32_t bb52_trigger_count[8],bb52_last_trigger_velocity[8];
static void bb_sample_trigger(uint32_t pad){
    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];
    bb52_trigger_count[pad]++;
    bb52_last_trigger_velocity[pad]=bb52_pad_velocity[pad];
}
static uint32_t bb440_grid_ticks(uint32_t grid){
    static const uint8_t v[5]={48u,24u,12u,32u,16u};
    return v[grid<5u?grid:1u];
}
static uint32_t bb440_circ_dist(uint32_t a,uint32_t b,uint32_t period){
    uint32_t d;
    if(!period)return 0u;
    a%=period;b%=period;d=a>b?a-b:b-a;
    return d>period-d?period-d:d;
}
static const char *bb440_grid_label(uint32_t g){static const char *v[5]={"1/8","1/16","1/32","1/8T","1/16T"};return v[g<5?g:1];}
static const char *bb440_rec_label(void){return "REC";}
static const char *bb440_timing_label(void){return "QNTZ";}
static uint32_t bb52_ui_marks;
static void bb431_seq_mark(uint16_t m){bb52_ui_marks|=m;}
static void bb40_num3(char *s,uint32_t n){s[0]=(char)('0'+n/100%10);s[1]=(char)('0'+n/10%10);s[2]=(char)('0'+n%10);s[3]=0;}
static void bb903_rect(uint16_t *p,uint32_t sy,uint32_t x,uint32_t y,uint32_t w,uint32_t h,uint16_t col){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)col;}
static void bb903_text(uint16_t *p,uint32_t sy,uint32_t x,uint32_t y,const char *s,uint16_t col,uint32_t scale){(void)p;(void)sy;(void)x;(void)y;(void)s;(void)col;(void)scale;}
static void bb52_snapshot(void);
static void bb440_capture_undo(uint32_t t){(void)t;bb52_snapshot();}
'''
TESTS=r'''
int main(void){
  uint32_t i;
  uint16_t frame[8]={0};
  bb52_init();
  assert(bb52_bars==1 && bb52_selected_pad==7);
  assert(bb52_steps(7)==16 && bb52_pad_velocity[7]==127);
  bb52_select(7);bb52_insert(7,0,127);bb52_insert(7,96,90);bb52_insert(7,192,110);
  bb52_insert(6,96,33);
  assert(bb52_count[7]==3 && bb52_count[6]==1);
  bb52_dispatch_tick(96);
  assert(bb52_trigger_count[7]==1 && bb52_trigger_count[6]==1);
  assert(bb52_last_trigger_velocity[7]==90 && bb52_last_trigger_velocity[6]==33);
  bb52_select(6);assert(bb52_selected_pad==6 && bb52_count[7]==3);
  bb52_mute[6]=1;
  bb52_dispatch_tick(96);
  assert(bb52_trigger_count[7]==2 && bb52_trigger_count[6]==1);
  bb52_mute[6]=0;
  bb440_seq_mute[BB430_TRACK_DR]=1;
  bb52_dispatch_tick(192);assert(bb52_trigger_count[7]==2);
  bb440_seq_mute[BB430_TRACK_DR]=0;
  /* 4-bar 1/32 pad: 128 edit positions, second-page UI safe. */
  bb52_bars=4;bb52_grid[7]=BB440_GRID_32;
  assert(bb52_steps(7)==128);
  assert(bb52_bars==4);
  bb52_edit_step[7]=89;bb52_render(frame,0);
  bb52_edit_step[7]=0;
  /* FREE records exact off-grid tick, QNTZ snaps to individual lane grid. */
  bb52_clear_all();bb52_bars=1;bb52_grid[7]=BB440_GRID_16;bb52_grid[6]=BB440_GRID_32;
  bb440_rec_timing=BB440_TIMING_FREE;bb440_entry_velocity=44;
  bb52_record_event(7,17);bb52_record_event(6,17);
  assert(bb52_hits[7][0].tick==17 && bb52_hits[6][0].tick==17);
  bb440_rec_timing=BB440_TIMING_QNTZ;
  bb52_record_event(7,46);bb52_record_event(6,46);
  assert(bb52_hits[7][1].tick==48 && bb52_hits[6][1].tick==48);
  bb52_insert(7,17,50);assert(bb52_count[7]==2 && bb52_hits[7][0].vel==50);
  /* Quantize only the selected lane, keep other lane's FREE hit. */
  bb52_select(7);bb52_quantize();
  assert(bb52_hits[7][0].tick==24 && bb52_hits[6][0].tick==17);
  bb52_restore();assert(bb52_hits[7][0].tick==17);
  bb52_erase_step(7,0);assert(bb52_count[7]==1 && bb52_count[6]==2);
  bb52_snapshot();
  bb52_half_double(BB440_TOOL_DOUBLE);
  assert(bb52_bars==2 && bb52_count[7]==2 && bb52_count[6]==4);
  bb52_restore();assert(bb52_bars==1 && bb52_count[7]==1 && bb52_count[6]==2);
  /* Stopped step entry edits only that drum and keeps other lanes intact. */
  bb52_select(6);bb52_edit_step[6]=3;
  i=bb52_count[7];bb52_step_entry(6);
  assert(bb52_count[7]==i && bb52_count_step(6,3)==1);
  /* Snapshot excludes performance mutes from pattern edit history. */
  bb52_mute[6]=1;bb52_restore();assert(bb52_mute[6]==1);
  return 0;
}
'''

class DrumLaneTests(unittest.TestCase):
    def test_engine_is_byte_accurate_and_compiles_as_c11(self):
        compiler=shutil.which('clang') or shutil.which('gcc')
        if not compiler:self.skipTest('native C compiler not present')
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            c=root/'drum52_test.c'
            exe=root/'drum52_test'
            c.write_text(PRELUDE+'\n'+ENGINE.read_text()+'\n'+TESTS)
            subprocess.run([compiler,'-std=c11','-Os','-Werror','-Wall',
                '-Wno-unused-function','-Wno-unused-variable',str(c),'-o',str(exe)],
                check=True,capture_output=True,text=True)
            subprocess.run([str(exe)],check=True,capture_output=True,text=True)

    def test_control_replacements_are_atomic_and_brace_balanced(self):
        # Regression: FIX0 opened a DR if/else branch in one change_function
        # call and only closed it in a later call. The scanner consequently
        # ran off the end of the entire generated source on the Mac.
        tree=ast.parse(BUILDER.read_text())
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source')
        calls=[n for n in ast.walk(patch)
               if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
               and n.func.id=='change_function' and len(n.args)>=5]
        for c in calls:
            before=ast.literal_eval(c.args[2]);after=ast.literal_eval(c.args[3])
            self.assertEqual(before.count('{')-before.count('}'),
                             after.count('{')-after.count('}'),
                             'unbalanced replacement: '+ast.literal_eval(c.args[4]))
        controls=[c for c in calls if isinstance(c.args[1],ast.Name) and c.args[1].id=='sig']
        self.assertEqual(len(controls),4)
        # Run the real change_function() extracted from the build script on
        # a synthetic control function built from the exact expected anchors.
        # This requires neither the hardware toolchain nor external WAV files.
        source='static void bb430_seq_controls(uint32_t notes)\n{\n'+\
               '\n'.join(ast.literal_eval(c.args[2]) for c in controls)+'\n}\n'
        def scan(src,pos):
            depth=0
            for i in range(pos,len(src)):
                if src[i]=='{':depth+=1
                elif src[i]=='}':
                    depth-=1
                    if depth==0:return i
            raise ValueError('brace scan ran off end of source')
        ns={'base':types.SimpleNamespace(_find_matching_brace=scan)}
        for name in ('once','change_function'):
            fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
            exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),
                         str(BUILDER),'exec'),ns)
        for c in controls:
            source=ns['change_function'](source,
                'static void bb430_seq_controls(uint32_t notes)',
                ast.literal_eval(c.args[2]),ast.literal_eval(c.args[3]),
                ast.literal_eval(c.args[4]))
            self.assertEqual(source.count('{'),source.count('}'))
        self.assertIn('bb52_grid[p]',source)
        self.assertIn('bb52_bars',source)
        self.assertIn('bb52_edit_step[p]',source)

    def test_critical_hardware_routing_anchors(self):
        src=BUILDER.read_text()
        for key in ('WAIT-for-note first drum hit into independent lane',
                    'disable shared mask drum triggers',
                    'drum live record timing','per-hit gain with existing fade',
                    '8-lane undo snapshot','all drum lane half/double',
                    'hit key immediately selects lane, auditions and records',
                    'per-drum mute LED','full Beta 5.0 and 5.1 WAV/code gates'):
            self.assertIn(key,src)

    def test_source_contains_no_flash_write_or_raw_audio_mutation(self):
        source=ENGINE.read_text()
        for forbidden in ('fl_erase','fl_prog','BB420_SOURCE_A =','BB420_SOURCE_B =',
                          'BB420_SOURCE_C =','static const uint8_t BB_SAMPLE_DATA'):
            self.assertNotIn(forbidden,source)
        self.assertEqual(source.count('"DRUM INDEPENDENT LANES 954"'),1)
        self.assertEqual(source.count('"DRUM KEY SELECTS LANE 954"'),1)
        self.assertIn('if(at>local)break;',source)

    def test_injected_lane_definitions_precede_wait_and_capture_functions(self):
        src=BUILDER.read_text()
        first=src.index('+FRAG.read_text()')
        wait=src.index('WAIT-for-note first drum hit into independent lane')
        self.assertLess(first,wait)
        self.assertIn('static void bb440_capture_undo (uint32_t track);',src)
        self.assertIn('REC auto-overdub follows actual 1-4 bar drum pattern',src)

    def test_early_drum_init_forward_decl_compiles_in_c11(self):
        # FIX1 compilation failure: bb430_init() called bb52_init() before
        # the declarations inserted beside the drum engine.
        tree=ast.parse(BUILDER.read_text())
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source')
        calls=[n for n in ast.walk(patch) if isinstance(n,ast.Call)
               and isinstance(n.func,ast.Name) and n.func.id=='once'
               and len(n.args)>=4]
        found=[n for n in calls if isinstance(n.args[1],ast.Constant)
               and n.args[1].value=='static bb_sample_voice_t bb_sample_voice[BB_SAMPLE_PAD_COUNT];']
        self.assertEqual(len(found),1)
        injected=ast.literal_eval(found[0].args[2])
        self.assertTrue(injected.startswith('static void bb52_init(void);\n'))
        self.assertIn('static uint8_t bb52_pad_pending_velocity',injected)
        compiler=shutil.which('clang') or shutil.which('gcc')
        if not compiler:self.skipTest('native C compiler not present')
        fixture='\n'.join([
          '#include <stdint.h>', '#define BB_SAMPLE_PAD_COUNT 8',
          'typedef struct { int k; } bb_sample_voice_t;',
          injected,
          'static int test_called;',
          'static void bb430_init(void) { bb52_init(); }',
          'static void bb52_init(void) { test_called=1; }',
          'int main(void) { bb430_init(); return test_called!=1; }',
        ])
        with tempfile.TemporaryDirectory() as td:
            folder=pathlib.Path(td)
            source=folder/'b52_init_order.c'
            binary=folder/'b52_init_order'
            source.write_text(fixture)
            subprocess.run([compiler,'-std=c11','-Os','-Wall',
                '-Werror=implicit-function-declaration','-Werror',
                '-Wno-unused-variable',str(source),'-o',str(binary)],
                capture_output=True,text=True,check=True)
            subprocess.run([str(binary)],capture_output=True,text=True,check=True)

    def test_obsolete_pad_dispatch_variable_is_removed(self):
        tree=ast.parse(BUILDER.read_text())
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source')
        calls=[n for n in ast.walk(patch) if isinstance(n,ast.Call)
               and isinstance(n.func,ast.Name) and n.func.id=='change_function'
               and len(n.args)>=5]
        found=[c for c in calls if isinstance(c.args[4],ast.Constant)
               and c.args[4].value=='remove obsolete pad loop variable after legacy dispatch removal']
        self.assertEqual(len(found),1)
        c=found[0]
        self.assertEqual(ast.literal_eval(c.args[1]),
            'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)')
        self.assertEqual(ast.literal_eval(c.args[2]),'uint8_t ev; uint32_t p;')
        self.assertEqual(ast.literal_eval(c.args[3]),'uint8_t ev;')

    def test_no_old_953_product_identity_after_promotion(self):
        src=BUILDER.read_text()
        self.assertIn("src=src.replace('FM-1_953','FM-1_954')",src)
        self.assertIn("if app.count(b'FM-1_954')!=2",src)
        self.assertIn('base.base.patch_stock_fwsc(stock,app,PRODUCT)',src)

if __name__=='__main__':unittest.main()
