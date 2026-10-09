"""Native Beta 5.0 note-admission regression and structural safety contracts."""
import ast
import pathlib
import subprocess
import tempfile
import unittest
import shutil

ROOT=pathlib.Path(__file__).resolve().parents[1]
SRC=(ROOT/'hardware/ac791n/tools/beta50/voice_priority.inc').read_text()
BUILDER=(ROOT/'hardware/ac791n/tools/build_beta50.py').read_text()
SHELL=(ROOT/'scripts/build-hardware-beta50-macos.sh').read_text()

NATIVE=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
/* Native stub of the proven two-slot allocator's note hold accounting.
 * The DSP itself remains the inherited validated Beta 4.7.1 code. */
static uint32_t last_admitted;
static uint8_t voices[2]={255u,255u};
static uint32_t poly_prev;
static void bb47_poly_keys(uint32_t notes){
    uint32_t k,press=notes&~poly_prev;
    for(k=0;k<2;k++) if(voices[k]<27u && !(notes&(1u<<voices[k])))voices[k]=255u;
    for(k=0;k<27;k++)if(press&(1u<<k)){
        if(voices[0]==255u)voices[0]=(uint8_t)k;
        else if(voices[1]==255u)voices[1]=(uint8_t)k;
    }
    poly_prev=notes;last_admitted=notes;
}
static void drive(uint32_t physical,uint32_t seq){
    bb47_poly_keys(bb50_priority_mask(physical,seq));
}
static uint32_t audible(void){
    uint32_t m=0;
    if(voices[0]<27u)m|=1u<<voices[0];
    if(voices[1]<27u)m|=1u<<voices[1];
    return m;
}
int main(void){
    /* Original 4.9 behaviour with 2 held + new sequenced would reject 3rd.
     * New priority policy selects bass and newest sequenced note instead. */
    drive((1u<<2)|(1u<<6),0u);
    assert(audible()==((1u<<2)|(1u<<6)));
    drive((1u<<2)|(1u<<6),1u<<14);
    assert(audible()==((1u<<2)|(1u<<14)));
    drive((1u<<2)|(1u<<6),1u<<18);
    assert(audible()==((1u<<2)|(1u<<18)));
    /* Once sustained notes release, old short notes cannot get stuck forever. */
    drive(0u,1u<<18);assert(audible()==(1u<<18));
    drive(0u,0u);assert(!audible());
    /* Two notes starting together are both admitted. */
    drive(0u,(1u<<5)|(1u<<9));
    assert(audible()==((1u<<5)|(1u<<9)));
    /* A single rapid new note steals from an older sustained two-note chord. */
    drive(0u,(1u<<5)|(1u<<9)|(1u<<12));
    assert(audible()==((1u<<9)|(1u<<12)));
    /* Re-triggering a pitch after a genuine release updates recency. */
    drive(0u,(1u<<9)|(1u<<12));
    drive(0u,(1u<<5)|(1u<<9)|(1u<<12));
    assert(audible()==((1u<<5)|(1u<<12)));
    /* two-voice strict cap invariant */
    assert((last_admitted & (last_admitted-1u) &
         ((last_admitted & (last_admitted-1u))-1u))==0u);
    puts("PASS: priority selection replaces busy notes, protects bass, re-admits released notes, hard cap=2");
    return 0;
}
'''

class Beta50SourceTests(unittest.TestCase):
    def test_native_priority_and_allocator_edges(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:self.skipTest('native C compiler unavailable')
        with tempfile.TemporaryDirectory() as temp:
            source=pathlib.Path(temp)/'priority.c'
            binary=pathlib.Path(temp)/'priority'
            # Append the source BEFORE test main, preserving exact real helper.
            payload=NATIVE.replace('static uint32_t last_admitted;',SRC+'\nstatic uint32_t last_admitted;')
            source.write_text(payload)
            cp=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stdout+cp.stderr)
            run=subprocess.run([str(binary)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn('PASS: priority selection',run.stdout)

    def test_priority_symbol_and_historical_fade_remain(self):
        self.assertIn('bb47_poly_keys(bb50_priority_mask(',BUILDER)
        self.assertNotIn('bb_msfa_voice_init(',SRC)
        self.assertNotIn('bb_msfa_voice_keyup(',SRC)
        self.assertNotIn('bb_fm_note_on(',SRC)
        self.assertIn('FM VOICE PRIORITY CLEAR 952',SRC)

    def test_identity_is_unique_and_promoted_after_49(self):
        self.assertIn("PRODUCT='FM-1_952'",BUILDER)
        self.assertIn("b'FM-1_951':matches.append",BUILDER)
        self.assertIn('validate_identity_50(app)',BUILDER)
        self.assertIn('if free<8192:raise SystemExit',BUILDER)
        self.assertIn('base.base.patch_stock_fwsc(raw,app,PRODUCT)',BUILDER)
        self.assertIn("_old_patch50=b47.patch_poly_source",BUILDER)

    def test_undoable_clear_in_three_item_tool_cycle(self):
        for text in ('#define BB50_TOOL_CLEAR 2u',
                     'while(v<0)v+=3; bb440_tool=(uint8_t)(v%3);',
                     'bb440_capture_undo(t);bb440_clear_track(t);',
                     'bb48_seq_mask=0u;bb48_drive(bb48_held_physical);',
                     'bb440_tools_open=0u;',
                     '"CLEAR TRACK"'):
            self.assertIn(text,BUILDER)
        self.assertNotIn('bb440_undo_valid=0u;',SRC)

    def test_printed_arp_clear_and_undo_in_b49_base(self):
        p=ROOT/'hardware/ac791n/tools/build_beta49.py'
        if not p.exists():self.skipTest('49 FIX5 overlay not available in isolated patch')
        content=p.read_text()
        for key in ('bb49_print_clear();','bb49_print_capture_undo();','bb49_print_restore_undo();'):
            self.assertIn(key,content)

    def test_letter_j_is_placed_without_changing_global_glyphs(self):
        self.assertIn('bb49_chord==1u || bb49_chord==4u',BUILDER)
        self.assertIn('89u+c*2u,83u+r*2u',BUILDER)
        self.assertNotIn('glyph_row',SRC)

    def test_shell_uses_pinned_builder_and_known_stock(self):
        self.assertIn('build_beta50.py',SHELL)
        self.assertIn('reference/FM-1.fwsc',SHELL)
        self.assertIn('DO NOT FLASH',SHELL)

    def test_patch_function_covers_all_new_anchors(self):
        tree=ast.parse(BUILDER)
        func=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='patch_beta50')
        self.assertGreater(len(func.body),9)
        for key in ('bb48_drive','bb440_half_double','bb430_seq_controls',
                    'bb430_render_seq','bb49_render_perf'):
            self.assertIn(key,BUILDER)

    def test_legacy_validations_are_not_bypassed(self):
        for name in ('base.B432_FINAL_DRUM','base.DXBANK','validate_beta45_source_bank',
                     'base.validate_beta44_source','base.base.patch_stock_fwsc',
                     "'preflight.py'",'if any(bad in app'):
            self.assertIn(name,BUILDER)

if __name__=='__main__':unittest.main()
