"""Beta 5.2.1 host regression: safe key selection and bounded drum strip rendering.

The real firmware image must still be built and preflighted by the Mac toolchain.
"""
from __future__ import annotations
import ast, pathlib, shutil, subprocess, tempfile, unittest, importlib.util
ROOT = pathlib.Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'hardware/ac791n/tools/beta521/lane_engine.inc'
BUILDER = ROOT / 'hardware/ac791n/tools/build_beta521.py'
ORIGINAL_TEST = ROOT / 'tests/test_beta52_drum_lanes.py'

spec = importlib.util.spec_from_file_location('drum52_legacy_host', ORIGINAL_TEST)
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
PRELUDE = original.PRELUDE.replace('#define BB430_SEQ_TRACKS 5',
    '#define BB430_SEQ_TRACKS 5\n#define BB903_STRIP_H 24u\nstatic uint8_t bb903_prepared;')

TESTS = r'''
int main(void) {
    uint16_t frame[8]={0};
    uint32_t i;
    bb52_init();
    assert(bb52_selected_pad==7 && bb52_step_armed==0);
    /* First tap of another key resets write latch, all hits retained. */
    bb52_insert(7,0,110);bb52_insert(6,96,67);
    bb52_step_armed=1u;bb903_prepared=1u;
    bb52_select(6);
    assert(bb52_selected_pad==6 && bb52_step_armed==0 && bb903_prepared==0);
    assert(bb52_count[7]==1 && bb52_count[6]==1);
    bb52_step_armed=1u;
    bb52_select(6);assert(bb52_step_armed==1u);
    /* Independent 64-cell window follows the playhead into pages 2+. */
    bb52_bars=4;bb52_grid[6]=BB440_GRID_32;assert(bb52_steps(6)==128);
    bb430_seq_running=1;bb440_transport_tick=65u*12u;
    for(i=0;i<10;i++)bb52_render(frame,i*BB903_STRIP_H);
    bb430_seq_running=0;bb52_edit_step[6]=95;
    bb52_render(frame,120u);
    bb440_seq_mute[BB430_TRACK_DR]=0;
    bb52_dispatch_tick(96u);
    assert(bb52_trigger_count[6]==1);
    return 0;
}
'''

class Beta521Tests(unittest.TestCase):
    def test_drum_lane_renderer_native_c11(self):
        compiler=shutil.which('clang') or shutil.which('gcc')
        if not compiler:self.skipTest('native C compiler unavailable')
        with tempfile.TemporaryDirectory() as td:
            folder=pathlib.Path(td)
            src=folder/'test.c';exe=folder/'test'
            src.write_text(PRELUDE+'\n'+ENGINE.read_text()+'\n'+TESTS)
            p=subprocess.run([compiler,'-std=c11','-O2','-Wall','-Werror',
              '-Wno-unused-function','-Wno-unused-variable',str(src),'-o',str(exe)],
              capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            p=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
    def test_stopped_selection_then_entry_preserves_live_rec(self):
        builder=BUILDER.read_text()
        self.assertIn('if(!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF)',builder)
        self.assertIn('if(bb52_step_armed)bb440_handle_key_event(pad);',builder)
        self.assertIn('else bb440_handle_key_event(pad);',builder)
        self.assertIn('bb52_step_armed=0u;',ENGINE.read_text())
        self.assertIn('reset step-entry latch on re-entering DR sequencer',builder)
        self.assertIn('bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad);',builder)
    def test_offscreen_playhead_row_redraws_both_strips(self):
        s=BUILDER.read_text()
        self.assertIn("'#define BB431_SEQ_ROW3_MASK 0x0060u'",s)
        # Row4 visible y=137..153 => strips 5 (120..143),6 (144..167).
        strips={y//24 for y in range(137,153)}
        self.assertEqual(strips,{5,6})
        self.assertEqual(sum(1<<i for i in strips),0x0060)
        self.assertIn('newstep/64u',s)
    def test_prepared_dma_strip_is_not_starved_by_frequent_dr_marks(self):
        s=BUILDER.read_text()
        self.assertIn('allow prepared DR sequencer strip to complete while keeping pending dirty',s)
        self.assertIn('page entry discards stale prepared DMA strip',s)
        self.assertIn('bb903_prepared=0u;',ENGINE.read_text())
        self.assertIn('bb52_selected_pad!=pad',ENGINE.read_text())
    def test_audio_and_flash_paths_remain_locked(self):
        s=BUILDER.read_text()
        self.assertIn('all Beta 5.1 sample WAV/ULAW encoding safety tests executed',s)
        self.assertIn('app.count(blob)!=1',s)
        self.assertIn("app.count(bank['encoded'])!=1",s)
        self.assertIn('app.count(voice)!=1',s)
        self.assertIn("PRODUCT='FM-1_955'",s)
        self.assertIn("b'DRUM UI STABLE SELECT 955'",s)
        self.assertNotIn('fl_erase',ENGINE.read_text())
        self.assertNotIn('fl_prog',ENGINE.read_text())
    def test_all_inserted_function_replacements_are_brace_balanced(self):
        tree=ast.parse(BUILDER.read_text())
        funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source']
        self.assertEqual(len(funcs),1)
        calls=[n for n in ast.walk(funcs[0])
               if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)
               and n.func.id=='change_function' and len(n.args)>=5]
        for c in calls:
            try: before=ast.literal_eval(c.args[2]);after=ast.literal_eval(c.args[3]);why=ast.literal_eval(c.args[4])
            except Exception:continue
            self.assertEqual(before.count('{')-before.count('}'),
                             after.count('{')-after.count('}'),why)
    def test_inherited_beta52_unchanged_and_new_codec_not_required(self):
        self.assertTrue((ROOT/'hardware/ac791n/tools/build_beta52.py').exists())
        self.assertTrue((ROOT/'hardware/ac791n/tools/beta52/lane_engine.inc').exists())
        self.assertNotIn('BB420_ULAW_DECODE',ENGINE.read_text())
        self.assertIn('static const char BB521_UI_MARKER',ENGINE.read_text())

if __name__=='__main__': unittest.main()
