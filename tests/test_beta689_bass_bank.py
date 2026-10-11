"""Bass first-ten sound bank and sample-edge de-click; host regression."""
from __future__ import annotations
import sys,unittest,subprocess,shutil,tempfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta689_bass_bank as p
import test_beta688_fm_gain as old

# Use the *actual Beta65 six-case Bass VCED patch code*, not the toy
# (void)physical stub inherited by legacy LCD/transport-only fixture tests.
# This ensures we test the first six patches byte-for-byte unchanged.
BASE_PATCH='''static void bb65_patch(uint8_t patch[155])
{
    uint32_t i,op,q;
    for(i=0u;i<155u;i++)patch[i]=BB65_INIT_VCED[i];
    /* Algorithm 32 is parallel; algorithm 31 has op0 -> op1 FM plus four
     * additional carrier outputs. Avoid relying on a fading modulator for
     * fundamental sustain: op5 remains strong in every patch. */
    patch[134]=(bb65_preset==2u || bb65_preset==4u || bb65_preset==5u)?30u:31u;
    patch[135]=0u;
    for(op=0u;op<6u;op++){
        q=op*21u;
        patch[q+0u]=96u;patch[q+1u]=52u;
        patch[q+2u]=35u;patch[q+3u]=65u;
        patch[q+4u]=99u;patch[q+5u]=96u;
        patch[q+6u]=94u;patch[q+7u]=0u;
        patch[q+16u]=0u;
        patch[q+17u]=0u;patch[q+18u]=1u;
        patch[q+19u]=0u;patch[q+20u]=7u;
    }
    /* Stable fundamental in all six patches. This is intentionally much
     * stronger than the 6.4 transient-focused patch's 85-level carrier. */
    patch[5u*21u+16u]=99u;
    switch(bb65_preset){
    case 0u: /* ROUND: mostly fundamental, just a touch of second harmonic */
        patch[4u*21u+16u]=39u;patch[4u*21u+18u]=2u;break;
    case 1u: /* BOOM BAP: fundamental holds; higher harmonic decays */
        patch[4u*21u+16u]=62u;patch[4u*21u+18u]=2u;
        patch[4u*21u+5u]=49u;patch[4u*21u+6u]=23u;
        patch[3u*21u+16u]=31u;patch[3u*21u+18u]=3u;break;
    case 2u: /* RUBBER: FM on op1 with slowly moving modulator */
        patch[1u*21u+16u]=84u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=56u;patch[0u*21u+18u]=2u;
        patch[0u*21u+5u]=61u;patch[0u*21u+6u]=35u;
        patch[4u*21u+16u]=28u;patch[4u*21u+18u]=2u;break;
    case 3u: /* REESE: nearby ratios / slight detune for motion */
        patch[4u*21u+16u]=86u;patch[4u*21u+18u]=1u;
        patch[4u*21u+19u]=2u;
        patch[3u*21u+16u]=42u;patch[3u*21u+18u]=2u;break;
    case 4u: /* ACID BITE: audible sustain with brighter modulated edge */
        patch[1u*21u+16u]=88u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=76u;patch[0u*21u+18u]=3u;
        patch[0u*21u+5u]=67u;patch[0u*21u+6u]=43u;
        patch[4u*21u+16u]=42u;patch[4u*21u+18u]=2u;break;
    case 5u: /* DX SLAP: strong held body behind short bright attack */
        patch[1u*21u+16u]=84u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=78u;patch[0u*21u+18u]=4u;
        patch[0u*21u+1u]=78u;patch[0u*21u+5u]=42u;
        patch[0u*21u+6u]=0u;
        patch[4u*21u+16u]=37u;patch[4u*21u+18u]=3u;break;
    default:break;
    }
}'''
BASE_NOTE='''static void bb65_note_on(uint32_t physical)
{
    uint8_t patch[155];
    if(physical>=27u)return;
    bb65_patch(patch);
    bb65_diag_peak=0u;bb65_diag_live_window=0u;
    bb65_diag_key=(uint8_t)physical;
    bb65_diag_triggers=(uint16_t)((bb65_diag_triggers+1u)%1000u);
    /* BASSLINE keyboard C2..D4 (MIDI 36..62), not 808 sub-note range.
     * Independent 6-op FM voice; keep all six upper FM slots untouched. */
    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(36u+physical),100u);
    bb65_active_note=(uint8_t)physical;
}'''
BASE_INIT='''static void bb65_init(void)
{
    uint32_t k;for(k=0u;k<BB65_STEPS;k++)bb65_pattern[k]=BB65_NONE;
    bb65_prev_held=0u;bb65_held=0u;bb65_active_note=BB65_NONE;
    bb65_seq_note=BB65_NONE;bb65_record=0u;bb65_undo_valid=0u;
    bb65_diag_peak=0u;bb65_diag_shown_peak=0u;
    bb65_diag_triggers=0u;bb65_diag_key=BB65_NONE;
    bb66_mode=BB66_OFF;bb66_recording=0u;bb66_countin_armed=0u;
    bb66_tools_open=0u;bb66_clear_confirm=0u;
    bb66_resize_pending=0u;bb66_clear_pending=0u;
    bb66_undo_good=0u;bb66_grid=BB440_GRID_16;
    bb66_timing=BB440_TIMING_QNTZ;bb66_swing=50u;
    bb66_rec_step=BB65_NONE;bb66_rec_key=BB65_NONE;
    for(k=0u;k<BB65_STEPS;k++){
        bb66_gate[k]=75u;bb66_free[k]=0u;bb66_raw[k]=0u;
    }
}'''


def fixture():
    src=old.p.patch(old.fixture())
    stub='''static void bb65_note_on(uint32_t physical)
{
    (void)physical;
}'''
    assert src.count(stub)==1
    source=p.NAMES_OLD+'\n'+BASE_PATCH+'\n'+BASE_NOTE+'\n'+BASE_INIT
    src=src.replace(stub,source,1)
    # The old UI-only fixture also omits the seventh-voice compute anchor.
    src+='\nstatic void test_bass_voice_hook(void){bb_msfa_voice_compute(&bb65_voice,bb65_block);}'
    return src

class BassSoundBank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=fixture()
        cls.after=p.patch(cls.before)

    def test_identity_and_ten_names(self):
        p.validate(self.after)
        self.assertEqual(self.after.count('"'+p.FEATURE+'"'),1)
        self.assertIn(p.NAMES_NEW,self.after)
        self.assertNotIn('FM-1_985',self.after)

    def test_first_six_preset_cases_unchanged(self):
        was=p.cdef(self.before,p.PATCH)[2]
        now=p.cdef(self.after,p.PATCH)[2]
        self.assertEqual(now.replace(p.EXTRA_CASES,'',1),was)

    def test_user_preset_selection_wrap_10(self):
        controls=p.cdef(self.after,p.CTRL)[2]
        self.assertIn('v%(int32_t)BB689_PRESET_COUNT',controls)
        self.assertNotIn('bb65_preset=(uint8_t)(v%6)',controls)
        self.assertIn('if(bb684_perf_open)',controls)

    def test_new_patch_metadata_and_sustained_fundamental(self):
        fp=p.cdef(self.after,p.PATCH)[2]
        self.assertIn('patch[5u*21u+16u]=99u;',fp)
        for i in range(6,10):
            self.assertEqual(fp.count(f'case {i}u:'),1)
        self.assertEqual(fp.count('patch[134]=30u;'),2)
        self.assertEqual(p.NAMES_NEW.count('PUNCH 808'),1)
        self.assertEqual(p.NAMES_NEW.count('FM GROWL'),1)

    def test_unchanged_sequencer_arp_lfo_dsp_ui(self):
        for sig in p.PRESERVE:
            if sig in self.before:
                self.assertEqual(p.cdef(self.after,sig)[2],p.cdef(self.before,sig)[2],sig)
        audio=p.cdef(self.after,p.AUDIO)[2]
        self.assertEqual(audio.count('s=bb_sample_mix_one(s);'),1)
        self.assertEqual(audio.count('s=bb440_click_mix_one(s);'),1)
        self.assertEqual(audio.count('s=bb_chop_mix_one(s);'),1)
        self.assertIn('bb688_fm_level((int32_t)sum)',audio)
        self.assertIn('bb686_gain_sample(bs,1u)',audio)

    def test_only_one_bass_audio_hook(self):
        oldaudio=p.cdef(self.before,p.AUDIO)[2]
        newaudio=p.cdef(self.after,p.AUDIO)[2]
        self.assertEqual(newaudio.replace(
            'int64_t bass=(int64_t)bb689_bass_soft_attack((int32_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT));',
            'int64_t bass=(int64_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT);',1),oldaudio)
        self.assertEqual(p.cdef(self.after,p.NOTE)[2].replace('    bb689_begin_bass_note();\n','',1),p.cdef(self.before,p.NOTE)[2])

    def test_c11_bass_soft_attack_declared_before_renderer(self):
        # Real generated order matters: renderer is BEFORE the Bass note helper.
        decl=p.SOFT_ATTACK_DECL
        self.assertEqual(self.after.count(decl),1)
        self.assertLess(self.after.index(decl),self.after.index(p.AUDIO))
        self.assertEqual(self.after.count(p.SOFT_ATTACK_DEF),1)
        with self.assertRaises(SystemExit):
            p.validate(self.after.replace(decl+'\n','',1))

    def test_c11_compile_call_before_definition_and_reject_missing_prototype(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('no host C compiler')
        source='''#include <stdint.h>
'''+p.SOFT_ATTACK_DECL+'''
static int32_t call_in_render(int32_t raw) { return bb689_bass_soft_attack(raw); }
'''+p.DEC_CLICK+'''
int main(void) { if(call_in_render(123)!=123)return 1; bb689_begin_bass_note(); return call_in_render(123)==123 ? 0 : 2; }
'''
        with tempfile.TemporaryDirectory() as td:
            fn=Path(td)/'render_first.c';exe=Path(td)/'render_first'
            fn.write_text(source)
            cmd=[cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',str(fn),'-o',str(exe)]
            build=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            fn.write_text(source.replace(p.SOFT_ATTACK_DECL+'\n','',1))
            bad=subprocess.run(cmd,capture_output=True,text=True)
            self.assertNotEqual(bad.returncode,0)
            self.assertTrue('implicit' in bad.stderr or 'conflicting' in bad.stderr, bad.stderr)

    def test_bass_attack_initializes_and_resets(self):
        self.assertIn('bb689_attack_left=0u',p.cdef(self.after,p.INIT)[2])
        self.assertEqual(p.cdef(self.after,p.NOTE)[2].count('bb689_begin_bass_note();'),1)
        self.assertEqual(p.DEC_CLICK.count('bb689_attack_left=BB689_ATTACK_FRAMES;'),1)

    def test_renders_without_64bit_dynamic_division(self):
        self.assertIn('>>7;',p.DEC_CLICK)
        self.assertNotIn('/BB689_ATTACK_FRAMES',p.DEC_CLICK)
        self.assertNotIn('/128u',p.DEC_CLICK)
        self.assertNotIn('calloc',p.DEC_CLICK)
        self.assertNotIn('malloc',p.DEC_CLICK)

    def test_reject_duplicate_and_missing_baseline(self):
        with self.assertRaises(SystemExit):p.patch(self.after)
        with self.assertRaises(SystemExit):p.patch(self.before.replace(p.NAMES_OLD,'static int dummy;'))
        with self.assertRaises(SystemExit):p.patch(self.before.replace('FM-1_985','FM-1_984'))
        with self.assertRaises(SystemExit):p.patch(self.before.replace('case 5u:', 'case 6u:'))

    def test_reject_mutated_bass_render_or_other_source(self):
        old='int64_t bass=(int64_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT);'
        with self.assertRaises(SystemExit):p.patch(self.before.replace(old,'int64_t bass=0;'))
        with self.assertRaises(SystemExit):p.patch(self.before.replace('    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(36u+physical),100u);','    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(60u+physical),100u);'))

    def test_c_compilation_patch_parameter_bounds_and_retrigger(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('no host C compiler')
        fn=p.cdef(self.after,p.PATCH)[2]
        # Compile the EXACT GENERATED PATCH body and 128-frame crossfade.
        source='''#include <stdint.h>
#include <string.h>
static uint8_t bb65_preset;
static const uint8_t BB65_INIT_VCED[155]={0};
'''+fn+'\n'+p.DEC_CLICK+'''
int main(void){
    uint8_t original[6][155],t[155];
    for(uint32_t n=0;n<10u;n++){
        bb65_preset=(uint8_t)n;bb65_patch(t);
        if(t[5u*21u+16u]!=99u)return 11;
        if(t[134]>31u)return 12;
        for(uint32_t j=0;j<155u;j++)if(t[j]>99u)return 13;
        if(n<6u)memcpy(original[n],t,155);
        if(n==8u||n==9u)if(t[134]!=30u)return 14;
    }
    for(uint32_t n=0;n<6u;n++){
        bb65_preset=(uint8_t)n;bb65_patch(t);
        if(memcmp(original[n],t,155)!=0)return 15;
    }
    bb689_prev_bass_sample=1000;bb689_begin_bass_note();
    if(bb689_bass_soft_attack(-1000)!=1000)return 21;
    for(uint32_t i=0;i<127u;i++)bb689_bass_soft_attack(-1000);
    if(bb689_attack_left!=0u)return 22;
    if(bb689_bass_soft_attack(-1000)!=-1000)return 23;
    bb689_prev_bass_sample=-500;bb689_begin_bass_note();
    if(bb689_bass_soft_attack(250)!=-500)return 24;
    if(bb689_bass_soft_attack(250)<-500)return 25;
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/'check.c';exe=Path(td)/'check';src.write_text(source)
            cmd=[cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)]
            build=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

if __name__=='__main__':unittest.main()
