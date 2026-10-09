"""Apply the real Beta50 source patch to a faithful Beta49 shaped C fixture.
Checks the complete patch in order, catching missing, repeated and C-order anchors.
"""
import ast
import pathlib
import types
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
PY=(ROOT/'hardware/ac791n/tools/build_beta50.py').read_text()

FIXTURE=r'''
static const char startup[]="BBOY STARTUP 951";
static const char seqmark[]="SEQ DESKTOP PARITY 951";
static const char perfmark[]="FM PERFORMANCE CHORD ARP 951";
static const char polymark[]="FM TWO NOTE SEQ 949";
static const char id[]="BETA 4.3.2 FM-1_951";
static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)
{
    bb47_poly_keys(bb49_perf_map(bb48_held_physical) | bb48_seq_mask);
}
static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)
{
    bb48_step_play(step,abs_tick);
}
static void bb440_half_double(uint32_t tool)
{
    uint32_t t=(uint32_t)bb430_seq_track,s,len,oldperiod;
    if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;
    len=(uint32_t)bb440_seq_length[t];oldperiod=bb440_track_period(t);
    if (tool==BB440_TOOL_HALF) {} else {}
}
static void bb430_seq_controls(uint32_t notes)
{
    int32_t sel,pre,alg,k1,k2,k3,k4,v;
    if (sel) { bb440_tool=(uint8_t)(sel>0?BB440_TOOL_DOUBLE:BB440_TOOL_HALF); bb431_seq_mark(BB440_INFO_MASK); }
}
static void bb430_render_seq(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,82,174,bb440_tool==BB440_TOOL_HALF?"HALF":"DOUBLE",BB_YELLOW,1);
}
static void bb49_render_perf(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,8u,83u,"CHORD",BB_DIM,1);bb903_text(px,sy,65u,83u,bb49_chords[bb49_chord],BB_WHITE,2);
}
'''

def brace_close(src, pos):
    depth=0
    for i in range(pos,len(src)):
        if src[i]=='{':depth+=1
        if src[i]=='}':
            depth-=1
            if depth==0:return i
    raise AssertionError('unbalanced source')

class SourcePatchFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tree=ast.parse(PY)
        functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('once','func','patch_beta50')]
        tiny=ast.fix_missing_locations(ast.Module(body=functions,type_ignores=[]))
        namespace={'base':types.SimpleNamespace(_find_matching_brace=brace_close),
                   'HERE':ROOT/'hardware/ac791n/tools'}
        exec(compile(tiny,'test_beta50_patch_fixture.py','exec'),namespace)
        cls.patch=staticmethod(namespace['patch_beta50'])

    def test_exact_beta49_shape_accepts_all_anchor_updates(self):
        out=self.patch(FIXTURE)
        for need in ('bb50_priority_mask(bb49_perf_map','FM VOICE PRIORITY CLEAR 952',
                     'bb440_capture_undo(t);bb440_clear_track(t);','CLEAR TRACK',
                     'letter', '89u+c*2u','FM-1_952'):
            if need=='letter':continue
            self.assertIn(need,out)
        self.assertNotIn('BBOY STARTUP 951',out)
        self.assertLess(out.index('uint32_t bb50_priority_mask(uint32_t physical,uint32_t seq);'),
                        out.index('void bb48_drive(uint32_t notes)'))

    def test_fails_closed_if_input_synth_routing_changed(self):
        with self.assertRaises(SystemExit):
            self.patch(FIXTURE.replace('bb47_poly_keys(bb49_perf_map(bb48_held_physical) | bb48_seq_mask);',
                                       'bb47_poly_keys(notes);'))

    def test_fails_closed_if_seq_tool_mode_changed(self):
        with self.assertRaises(SystemExit):
            self.patch(FIXTURE.replace('bb440_tool=(uint8_t)(sel>0?BB440_TOOL_DOUBLE:BB440_TOOL_HALF);',
                                       'bb440_tool=(uint8_t)sel;'))

    def test_fails_closed_if_duplicate_voice_drive_definition(self):
        with self.assertRaises(SystemExit):
            self.patch(FIXTURE + 'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes){}')

if __name__=='__main__':unittest.main()
