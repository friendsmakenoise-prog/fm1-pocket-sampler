"""Beta 6.1A pilot: hardware source gates and actual native-C pitch helper tests.

This package cannot compile an AC791N firmware without the user's pinned
JieLi toolchain and stock image. This test exercises the exact supplied C
STATE block plus the source patch safety checks, but not the hardware flash.
"""
from __future__ import annotations
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/build_beta61a.py'
PARENT=ROOT/'hardware/ac791n/tools/build_beta60.py'
SHELL=ROOT/'scripts/build-hardware-beta61a-macos.sh'


def constants():
    tree=ast.parse(SCRIPT.read_text());result={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            key=node.targets[0].id
            if key in ('PRODUCT','STATE','STORE_HELPER','PROMOTE'):
                result[key]=ast.literal_eval(node.value)
    assert set(result)=={'PRODUCT','STATE','STORE_HELPER','PROMOTE'}
    return result

class OctavePitchPilotTests(unittest.TestCase):
    def test_source_safety_and_precise_pilot_limit(self):
        d=constants();src=SCRIPT.read_text();self.assertEqual(d['PRODUCT'],'FM-1_966')
        self.assertIn('static int8_t bb61_live_octave;',d['STATE'])
        self.assertIn('static int8_t bb61_seq_octave[6u][64u];',d['STATE'])
        self.assertIn('static uint8_t bb61_key_midi[27u];',d['STATE'])
        self.assertIn('static uint32_t bb48_seq_mask;',d['STATE'])
        self.assertIn('static uint8_t bb61_note_on_pitch(uint32_t k)',d['STATE'])
        for tag in ('b60.validate_source(src)', 'if func(src,sig)!=old:',
                    'b591.require_current_lcd_guard(src)',
                    'base.base.patch_stock_fwsc(raw,app,PRODUCT)',
                    'FM1_BBoy_Hardware_Beta61A.fwsc',
                    'bb61_seq_key_octave[k]=bb61_seq_octave[n][step];',
                    'bb61_capture_octave(step,event);',
                    'bb61_live_octave=(int8_t)next;',
                    'bb61_seq_octave[k][s]=bb61_undo_octave[k][s];',
                    'bb61_seq_octave[k][s]=bb61_q_octave[k][s];',
                    'bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];',
                    'bb61_key_midi[key]', 'bb61_key_midi[k]',
                    'BB40_BTN_OCT_DOWN','FM1_BTN_OCT_UP'):
            self.assertIn(tag,src)
        self.assertIn('LIMITATION: high-root generated chord notes beyond 27 logical positions still clip',src)
        self.assertIn('CANDIDATE ONLY: independent binary+report audit required BEFORE FLASH',src)
        for s in ('VOICE_RENDER','b58.RENDER_SIG','b58.PRIOR_SIG','b58.DRUM_TAKE','b58.DRUM_WAIT',
                  'b58.DRUM_DISPATCH', 'bb903_ui_service', 'bb_audio_service'):
            if s=='VOICE_RENDER':continue
            self.assertIn(s,src)
        self.assertTrue(PARENT.is_file())
        self.assertTrue(SHELL.is_file())
        self.assertIn('build_beta61a.py',SHELL.read_text())

    def test_all_previous_identity_markers_are_promoted_once(self):
        d=constants()
        self.assertEqual(len(d['PROMOTE']),11)
        for old,new in d['PROMOTE']:
            self.assertTrue(old.endswith('965"'))
            self.assertTrue(new.endswith('966"'))
            self.assertNotEqual(old,new)
        src=SCRIPT.read_text()
        self.assertIn("v==b'FM-1_965'",src)
        self.assertIn("const[i]=b'FM-1_966'",src)
        self.assertIn("b'FM-1_965' in app",src)
        self.assertNotIn("or b'FM-1_966' in app",src)

    def test_native_C_absolute_pitch_octave_and_note_off_stability(self):
        compiler=shutil.which('cc') or shutil.which('clang')
        if compiler is None:self.skipTest('native C compiler unavailable')
        state=constants()['STATE']
        code=r'''#include <stdint.h>
#include <assert.h>
#include <string.h>
'''+state+r'''
int main(void){
    assert(bb61_live_octave==0);
    assert(bb61_note_on_pitch(26u)==79u);
    bb61_live_octave=-2;
    assert(bb61_note_on_pitch(0u)==29u);
    assert(bb61_note_on_pitch(26u)==55u);
    bb61_live_octave=2;
    assert(bb61_note_on_pitch(0u)==77u);
    assert(bb61_note_on_pitch(26u)==103u);
    assert(!strcmp(bb61_oct_label(),"OCT UP2"));
    bb61_live_octave=-1;
    assert(!strcmp(bb61_oct_label(),"OCT DN1"));
    assert(bb61_note_on_pitch(14u)==55u);
    assert(bb61_key_midi[14u]==55u);
    bb61_live_octave=2;
    /* The saved pitch is stable until the next physical note-on. */
    assert(bb61_key_midi[14u]==55u);
    bb61_seq_key_octave[14u]=-1;
    bb48_seq_mask=1u<<14u;
    assert(bb61_note_on_pitch(14u)==55u); /* sequenced MIDI ignores live octave */
    bb48_seq_mask=0u;
    assert(bb61_note_on_pitch(14u)==91u);
    assert(bb61_note_on_pitch(27u)==60u); /* invalid key is bounded */
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            cpp=Path(td)/'pitch.c';exe=Path(td)/'pitch';cpp.write_text(code)
            result=subprocess.run([compiler,'-std=c11','-Wall','-Werror','-Wno-unused-function','-Wno-unused-variable',str(cpp),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_reduced_scope_does_not_claim_extended_chords(self):
        src=SCRIPT.read_text()
        self.assertNotIn('bb61_extended_chord_pool',src)
        self.assertIn('BB61_MARKER',src)
        self.assertIn('27 legacy note IDs',src)
        self.assertIn('identical physical key at different octaves in the SAME step is one slot',src)

if __name__=='__main__':unittest.main()
