"""FM mixer-only -6dB and nonlinear low-level taper, Beta6.8.8."""
from __future__ import annotations
import unittest,sys,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta688_fm_gain as p
import test_beta687_arp_print as old

def fixture():
    src=old.p.patch(old.fixture())
    a,b,audio=p.cdef(src,p.AUDIO)
    needle='            int32_t s=bb53_gain_i32((int32_t)sum,3u);'
    assert audio.count(needle)==1
    # Only the toy fixture lacks the real 24-bit clamp; include the exact
    # live-code audio invariant required by Beta688 source guards.
    audio=audio.replace(needle,'            if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;\n'
         '            if(sum<(-0x800000LL))sum=-0x800000LL;\n'+needle,1)
    return p.replace_function(src,p.AUDIO,audio,'test-only live FM limiters')

class FmMixerHeadroom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=fixture()
        cls.after=p.patch(cls.before)

    def test_identity_and_markers(self):
        p.validate(self.after)
        self.assertIn('FM-1_985',self.after)
        self.assertNotIn('FM-1_984',self.after)
        self.assertEqual(self.after.count('"'+p.FEATURE+'"'),1)

    def test_fm_gain_after_mono_sum_clip_before_lfo(self):
        audio=p.cdef(self.after,p.AUDIO)[2]
        self.assertIn(p.REPLACEMENT,audio)
        self.assertNotIn(p.EXISTING,audio)
        self.assertLess(audio.index('if(sum>0x7FFFFFLL)'),audio.index(p.REPLACEMENT))
        self.assertLess(audio.index(p.REPLACEMENT),audio.index('s=(int32_t)bb686_gain_sample((int64_t)s,0u);'))

    def test_real_baseline_clip_syntax_matches_original_renderer(self):
        # Original build_beta55.py FM_RENDER uses the unparenthesised RHS.
        # This exact check caught the Beta688 false-positive guard STOP.
        audio=p.cdef(self.before,p.AUDIO)[2]
        upper='if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;'
        lower='if(sum<(-0x800000LL))sum=-0x800000LL;'
        self.assertEqual(audio.count(upper),1)
        self.assertEqual(audio.count(lower),1)
        self.assertNotIn('sum=(-0x800000LL);',audio)
        trimmed=p.cdef(self.after,p.AUDIO)[2]
        self.assertIn(lower,trimmed)
        self.assertIn(upper,trimmed)

    def test_guard_rejects_genuine_clip_mutations(self):
        limiter='if(sum<(-0x800000LL))sum=-0x800000LL;'
        self.assertEqual(self.before.count(limiter),1)
        for mutated in ('if(sum<(-0x800000LL))sum=-0x7FFFFFLL;',
                        'if(sum<(-0x800000LL))sum=(-0x800000LL);'):
            broken=self.before.replace(limiter,mutated)
            with self.subTest(mutated=mutated):
                with self.assertRaisesRegex(SystemExit,'FM sample boundary clip changed'):
                    p.patch(broken)

    def test_other_paths_unchanged(self):
        for sig in ('static void bb65_tick(uint32_t tick)',
                    'static void bb65_input(uint32_t notes)',
                    'static void bb686_lfo_block(void)',
                    'static void bb430_set_leds(void)',
                    'static void normal_loop(void)',
                    'static void bb430_handle_buttons(uint32_t notes)',
                    'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)'):
            self.assertEqual(p.cdef(self.before,sig)[2],p.cdef(self.after,sig)[2],sig)
        self.assertIn('bb686_gain_sample(bs,1u)',p.cdef(self.after,p.AUDIO)[2])
        self.assertIn('s=bb_sample_mix_one(s);',p.cdef(self.after,p.AUDIO)[2])
        self.assertIn('s=bb440_click_mix_one(s);',p.cdef(self.after,p.AUDIO)[2])
        self.assertIn('s=bb_chop_mix_one(s);',p.cdef(self.after,p.AUDIO)[2])

    def test_lut_has_consistent_quiet_control(self):
        self.assertEqual(len(p.LEVELS),101)
        self.assertEqual(p.LEVELS[0],0)
        self.assertEqual(p.LEVELS[100],16384)
        self.assertEqual(p.LEVELS[50],4096)
        self.assertTrue(all(x<=y for x,y in zip(p.LEVELS,p.LEVELS[1:])))
        self.assertLessEqual(p.LEVELS[28],1311)
        self.assertGreater(p.LEVELS[28],1200)
        self.assertLess(p.LEVELS[4],p.LEVELS[28])

    def test_mute_and_level_bounds_retained(self):
        self.assertIn('if(level>100u)level=100u;',p.RUNTIME)
        self.assertIn('if(bb53_mute[3u])return 0;',p.RUNTIME)
        self.assertIn('bb53_level[3u]',p.RUNTIME)
        self.assertNotIn('bb53_level[0u]',p.RUNTIME)
        self.assertNotIn('bb53_level[1u]',p.RUNTIME)
        self.assertNotIn('bb53_level[2u]',p.RUNTIME)

    def test_no_variable_64bit_division(self):
        fn=p.RUNTIME.split(p.HELPER,1)[1]
        self.assertIn('/32768LL',fn)
        self.assertNotIn('/(uint64_t)',fn)
        self.assertNotIn('/level',fn)
        self.assertNotIn('s=bb53_gain_i32',fn)

    def test_reject_duplicate_or_wrong_source(self):
        with self.assertRaises(SystemExit):p.patch(self.after)
        with self.assertRaises(SystemExit):p.patch(self.before.replace('FM-1_984','FM-1_983'))
        with self.assertRaises(SystemExit):p.patch(self.before.replace(p.EXISTING,'            int32_t s=0;'))

    def test_compiled_c_mixer_curve_and_other_tracks(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('C compiler missing')
        code='''#include <stdint.h>
static volatile uint8_t bb53_level[5]={100u,100u,100u,65u,100u};
static uint8_t bb53_mute[5]={0u,0u,0u,0u,0u};
'''+p.RUNTIME+'''
int main(void){
    int32_t input=100000;
    bb53_level[3]=100;
    if(bb688_fm_level(input)!=50000)return 1;
    if(bb688_fm_level(-input)!=-50000)return 2;
    bb53_level[3]=50;
    if(bb688_fm_level(input)!=12500)return 3;
    bb53_level[3]=28;
    if(bb688_fm_level(input)<3700||bb688_fm_level(input)>4200)return 4;
    bb53_level[3]=4;
    if(bb688_fm_level(input)<0||bb688_fm_level(input)>150)return 5;
    bb53_level[3]=100;
    bb53_mute[3]=1;
    if(bb688_fm_level(input)!=0)return 6;
    bb53_mute[3]=0;
    bb53_level[3]=255;
    if(bb688_fm_level(input)!=50000)return 7;
    bb53_level[3]=0;
    if(bb688_fm_level(input)!=0)return 8;
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'test.c'; exe=Path(tmp)/'test'
            source.write_text(code)
            built=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',str(source),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)

if __name__=='__main__': unittest.main()
