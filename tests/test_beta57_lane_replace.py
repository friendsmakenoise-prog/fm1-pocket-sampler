"""B-Boy 5.7 target-scope source and native-C tests; no device access."""
from __future__ import annotations
import ast
from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta57.py'


def brace_end(text,op):
    count=0
    for k in range(op,len(text)):
        if text[k]=='{':count+=1
        elif text[k]=='}':
            count-=1
            if not count:return k+1
    raise AssertionError('unclosed test source C brace')


def definitions(src,sig):
    out=[];pos=0
    while True:
        start=src.find(sig,pos)
        if start<0:break
        pos=start+len(sig)
        k=pos
        while k<len(src) and src[k].isspace():k+=1
        if k<len(src) and src[k]=='{':out.append((start,brace_end(src,k)))
    if len(out)!=1:raise SystemExit(f'STOP: expected one real C definition: {sig}')
    return out[0]


def c_func(src,sig):
    a,b=definitions(src,sig)
    return src[a:b]


def c_edit(src,sig,old,new,label):
    a,b=definitions(src,sig)
    if src[a:b].count(old)!=1:raise SystemExit('STOP: bad fixture '+label)
    return src[:a]+src[a:b].replace(old,new,1)+src[b:]


def extract_patch():
    tree=ast.parse(BUILDER.read_text())
    ids={'once','get_func','patch_lane_take','validate_source'}
    nodes=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ids]
    assert len(nodes)==len(ids)
    constants={}
    needed={'DRUM_CLEAR_HELPER','PROMOTE','PRODUCT','BEGIN_SIG','WAIT_SIG','CLEAR_SIG','UNDO_SIG','DRUM_SIG','MIX_SIG','VOICE_SIG'}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in needed:
                constants[node.targets[0].id]=ast.literal_eval(node.value)
    assert len(constants)==len(needed)
    class Fake56:
        _c_function=staticmethod(c_func)
        definition_bounds=staticmethod(definitions)
        edit_c_function=staticmethod(c_edit)
        @staticmethod
        def validate_source(src):
            if '"BBOY STARTUP 960"' not in src or '"FM USER CHORD FOUR 960"' not in src:
                raise SystemExit('STOP: not expected inherited Beta56 firmware')
    ns={'b56':Fake56,**constants}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(BUILDER),'exec'),ns)
    return ns


def fixture():
    return r'''
static const char s0[]="BBOY STARTUP 960";
static const char s1[]="SEQ DESKTOP PARITY 960";
static const char s2[]="FM PERFORMANCE CHORD ARP 960";
static const char s3[]="FM VOICE PRIORITY CLEAR 960";
static const char s4[]="FM FOUR VOICE SAFE DSP 960";
static const char s5[]="FM USER CHORD FOUR 960";
static const char id[]="BETA 4.3.2 FM-1_960";
#define BB52_PADS 16u
static uint8_t bb52_bars,bb52_undo_bars,bb52_selected_pad;
static uint8_t bb52_count[BB52_PADS];
static void bb52_clear_all(void){uint32_t p;for(p=0u;p<BB52_PADS;p++)bb52_count[p]=0u;}
static void bb440_clear_track(uint32_t track)
{
    if (track>=BB430_SEQ_TRACKS) return;
    if(track==BB430_TRACK_DR)bb52_clear_all();
}
static void bb440_capture_undo(uint32_t track)
{
    if(track==BB430_TRACK_DR)bb52_snapshot();
}
static void bb52_dispatch_tick(uint32_t tick){(void)tick;}
static __attribute__((noinline,used)) void bb_fm_render(int32_t *out){(void)out;}
static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes){(void)notes;}
static void bb440_begin_take(uint32_t now)
{
    uint32_t track=bb440_armed_track<BB430_SEQ_TRACKS?(uint32_t)bb440_armed_track:(uint32_t)bb430_seq_track;
    if (track>=BB430_SEQ_TRACKS) return;
    bb440_capture_undo(track);
    if (bb440_rec_mode==BB440_REC_REC) bb440_clear_track(track);
    bb440_recording_active=1u;
}
static void bb440_handle_key_event(uint32_t event)
{
    uint32_t track=(uint32_t)bb430_seq_track;
    if (!bb430_seq_running && bb440_rec_mode==BB440_REC_WAIT) {
        bb440_capture_undo(track); bb440_clear_track(track);
        bb440_rec_mode=BB440_REC_REC;
        bb440_store_event(track,0u,event,0u,0u);
    }
}
'''

class Beta57DrumRecordTests(unittest.TestCase):
    def test_normal_replace_clears_only_selected_pad_after_undo(self):
        ns=extract_patch(); src=ns['patch_lane_take'](fixture()); begin=c_func(src,ns['BEGIN_SIG'])
        self.assertIn('if(track==BB430_TRACK_DR)bb57_clear_selected_drum();',begin)
        self.assertIn('else bb440_clear_track(track);',begin)
        self.assertLess(begin.index('bb440_capture_undo(track);'),begin.index('bb57_clear_selected_drum();'))
        self.assertIn('bb440_rec_mode==BB440_REC_REC',begin)

    def test_wait_first_note_clear_is_lane_scoped(self):
        ns=extract_patch(); src=ns['patch_lane_take'](fixture()); wait=c_func(src,ns['WAIT_SIG'])
        self.assertIn('if(track==BB430_TRACK_DR)bb57_clear_selected_drum();',wait)
        self.assertIn('else bb440_clear_track(track);',wait)
        self.assertLess(wait.index('bb440_capture_undo(track);'),wait.index('bb57_clear_selected_drum();'))

    def test_explicit_clear_track_and_other_audio_unmodified(self):
        ns=extract_patch(); a=fixture(); b=ns['patch_lane_take'](a)
        for sig in (ns['CLEAR_SIG'],ns['UNDO_SIG'],ns['DRUM_SIG'],ns['MIX_SIG'],ns['VOICE_SIG']):
            self.assertEqual(c_func(a,sig),c_func(b,sig))
        self.assertIn('bb52_clear_all();',c_func(b,ns['CLEAR_SIG']))
        self.assertIn('bb52_count[p]=0u;',c_func(b,'static void bb57_clear_selected_drum(void)'))

    def test_old_version_cannot_survive_or_apply_twice(self):
        ns=extract_patch(); result=ns['patch_lane_take'](fixture())
        self.assertIn('FM-1_961',result)
        self.assertNotIn('FM-1_960',result)
        for _,new in ns['PROMOTE']:self.assertEqual(result.count(new),1)
        with self.assertRaises(SystemExit):ns['patch_lane_take'](result)

    def test_fail_closed_on_unexpected_take_record_anchor(self):
        ns=extract_patch()
        with self.assertRaises(SystemExit):
            ns['patch_lane_take'](fixture().replace('bb440_rec_mode==BB440_REC_REC','bb440_rec_mode==BB440_REC_OVR',1))
        with self.assertRaises(SystemExit):
            ns['patch_lane_take'](fixture().replace('bb440_capture_undo(track); bb440_clear_track(track);','bb440_capture_undo(track);',1))
        with self.assertRaises(SystemExit):
            ns['patch_lane_take'](fixture().replace('if(track==BB430_TRACK_DR)bb52_clear_all();','if(track==BB430_TRACK_DR)bb52_count[0]=0u;',1))

    def test_new_helper_native_c_limits_clear_to_selected_16_pad(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:self.skipTest('no native C compiler')
        ns=extract_patch(); src=ns['patch_lane_take'](fixture())
        helper=c_func(src,'static void bb57_clear_selected_drum(void)')
        test=r'''
#include <stdint.h>
#include <assert.h>
#define BB52_PADS 16u
static uint8_t bb52_count[BB52_PADS];
static uint8_t bb52_selected_pad;
'''+helper+r'''
int main(void){
  unsigned i,j;
  for(j=0;j<16;j++){
     for(i=0;i<16;i++)bb52_count[i]=(uint8_t)(i+1u);
     bb52_selected_pad=(uint8_t)j;
     bb57_clear_selected_drum();
     for(i=0;i<16;i++)assert(bb52_count[i]==(i==j?0u:i+1u));
  }
  bb52_selected_pad=16u;
  for(i=0;i<16;i++)bb52_count[i]=17u;
  bb57_clear_selected_drum();
  for(i=0;i<16;i++)assert(bb52_count[i]==17u);
  return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'test.c';exe=Path(d)/'test';c.write_text(test)
            r=subprocess.run([cc,'-std=c11','-O1','-Wall','-Wextra','-Werror',str(c),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)

    def test_source_only_changes_target_function_bodies_and_identity(self):
        ns=extract_patch();src=fixture();res=ns['patch_lane_take'](src)
        # Reversing only the allowed insertions and tag substitutions must
        # reconstruct every byte of the original generated fixture.
        helper=ns['DRUM_CLEAR_HELPER']+'\n'
        self.assertIn(helper,res)
        reversed_src=res.replace(helper,'',1)
        reversed_src=c_edit(reversed_src,ns['BEGIN_SIG'],
            '    if (bb440_rec_mode==BB440_REC_REC) {\n'
            '        if(track==BB430_TRACK_DR)bb57_clear_selected_drum();\n'
            '        else bb440_clear_track(track);\n'
            '    }',
            '    if (bb440_rec_mode==BB440_REC_REC) bb440_clear_track(track);','undo')
        reversed_src=c_edit(reversed_src,ns['WAIT_SIG'],
            '        bb440_capture_undo(track);\n'
            '        if(track==BB430_TRACK_DR)bb57_clear_selected_drum();\n'
            '        else bb440_clear_track(track);',
            '        bb440_capture_undo(track); bb440_clear_track(track);','undo')
        for old,new in ns['PROMOTE']:reversed_src=reversed_src.replace(new,old)
        reversed_src=reversed_src.replace(ns['PRODUCT'],'FM-1_960')
        self.assertEqual(src,reversed_src)

if __name__=='__main__':unittest.main()
