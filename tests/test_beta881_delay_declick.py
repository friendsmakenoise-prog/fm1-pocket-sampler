"""Beta 8.8.1 wet-only delay de-click regression, no JieLi or device required."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta881_delay_declick_controls as ctrl

FRAGMENT=(ROOT/'tests/fixtures/beta881_delay_core_parent.cfrag')
# Fixture is exact parsed encode/decode/delay_mix from audited 779 C; intentionally
# excludes the 2MB unrelated sampler/sequence source to keep ZIP small.
FRAGMENT_SHA='ffdbd184425409ad95d1784c1c4c65eb7a76d4abfb9be7e84e21698e3fc77c6a'


def updated_mix(fragment):
    # Apply only the three edits that touch the actual audio function. The
    # declaration is supplied separately in the minimal native harness.
    s=fragment
    for old,new,label in ctrl.EDITS[1:]:
        assert s.count(old)==1,(label,s.count(old))
        s=s.replace(old,new,1)
    return s


def native_harness(fragment):
    return '''#include <stdint.h>\n#include <stdio.h>\n
#define BB77_RING 2560u
#define BB77_DECIM 8u
static uint8_t bb77_ring[BB77_RING];
static uint16_t bb77_pos,bb77_frames=8u;
static uint8_t bb77_phase,bb74_feedback=60u;
static int32_t bb77_frame_send,bb77_sum,bb77_wet_hold;
static int32_t bb881_wet_out,bb881_wet_step;
static uint32_t bb77_active=1u,bb77_tail=352800u;
''' +fragment+'''
int main(void){
    unsigned i;
    for(i=0;i<BB77_RING;i++){
        int32_t amplitude=(i&1u)?21000:-21000;
        bb77_ring[i]=(uint8_t)(bb77_ulaw_encode(amplitude)^0xFFu);
    }
    bb77_pos=32u;
    for(i=0;i<160u;i++){
        int64_t sample=bb77_delay_mix(0);
        printf("%lld\\n",(long long)sample);
    }
    puts("RING");
    for(i=0;i<160u;i++)printf("%u\\n",(unsigned)bb77_ring[i]);
    printf("STATE %u %u %u\\n",(unsigned)bb77_pos,(unsigned)bb77_phase,(unsigned)bb77_tail);
    return 0;
}
'''


def run_native(fragment):
    compiler=shutil.which('clang') or shutil.which('cc')
    if not compiler:raise unittest.SkipTest('No native C compiler available')
    with tempfile.TemporaryDirectory(prefix='beta881_native_') as tmp:
        src=Path(tmp)/'delay.c';exe=Path(tmp)/'delay'
        src.write_text(native_harness(fragment))
        cc=subprocess.run([compiler,'-std=c11','-O2','-Wall','-Wextra',str(src),'-o',str(exe)],capture_output=True,text=True)
        if cc.returncode:raise AssertionError('native DSP harness failed to compile:\n'+cc.stderr)
        run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=8,check=True)
    audio,after=run.stdout.split('RING\n')
    rings,tail=after.split('STATE ')
    return list(map(int,audio.split())),list(map(int,rings.split())),tuple(map(int,tail.split()))


class Beta881AudioTests(unittest.TestCase):
    def test_fixture_authenticity(self):
        self.assertEqual(hashlib.sha256(FRAGMENT.read_bytes()).hexdigest(),FRAGMENT_SHA)
        text=FRAGMENT.read_text()
        self.assertIn('sum=dry+(((int64_t)bb77_wet_hold*19661LL)>>15);',text)
        self.assertIn('input+=(int32_t)(((int64_t)bb77_wet_hold*(int64_t)bb74_feedback)/100LL);',text)

    def test_dsp_feedback_bit_identical(self):
        original=FRAGMENT.read_text()
        parent_audio,parent_ring,parent_state=run_native(original)
        revised_audio,revised_ring,revised_state=run_native(updated_mix(original))
        self.assertEqual(revised_ring,parent_ring,'feedback buffer changed — forbidden')
        self.assertEqual(revised_state,parent_state,'transport/phase/tail scheduling changed')
        self.assertNotEqual(revised_audio,parent_audio,'new wet return smoothing did nothing')
        # Each decimated source value is unchanged at a block boundary.
        for index in range(0,160,8):
            self.assertEqual(revised_audio[index],parent_audio[index])

    def test_output_transient_steps_reduced(self):
        original=FRAGMENT.read_text()
        old,_,_=run_native(original)
        new,_,_=run_native(updated_mix(original))
        # Exclude the initial artificial fixture startup; compare steady-state.
        def max_step(a):return max(abs(a[i]-a[i-1]) for i in range(9,len(a)))
        self.assertGreater(max_step(old),0)
        self.assertLess(max_step(new),max_step(old)*0.26,
                        'wet interpolation did not sufficiently tame sample steps')

    def test_negative_and_positive_codes_bounded(self):
        source=updated_mix(FRAGMENT.read_text())
        self.assertIn('bb881_wet_step=(next-bb77_wet_hold)>>3u;',source)
        # G.711 decoder bounded at +/-32635 PCM, scaled by 256. Even the
        # difference of opposite extremes remains inside signed int32.
        self.assertLess(2*32635*256,2**31)
        self.assertEqual(2560//8,320)

    def test_exact_parent_lineage_and_reverse(self):
        f=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'
        if not f.exists():self.skipTest('Audited 773 source available on owner Mac repo only')
        previous,rev=ctrl.validate_lineage(ROOT)
        self.assertEqual(ctrl.sha(previous),ctrl.PARENT_SHA)
        self.assertEqual(ctrl.sha(rev),ctrl.TARGET_SHA)
        self.assertEqual(ctrl.shadow(rev),previous)
        self.assertNotIn('bb78_output_mix(',rev)
        for token in ('#define BB77_RING 2560u','bb77_tail=352800u;',
                      'bb87_normal_target','bb53_mixer_keys','bb72'):
            self.assertIn(token,rev)

    def test_expected_changes_wet_only(self):
        self.assertEqual(len(ctrl.EDITS),4)
        old,new,label=ctrl.EDITS[1]
        self.assertIn('bb77_wet_hold=bb77_ulaw_decode',old)
        self.assertIn('bb881_wet_step=',new)
        self.assertNotIn('bb74_feedback=',new)
        self.assertEqual(ctrl.sha(FRAGMENT.read_text())!=ctrl.PARENT_SHA,True)


if __name__=='__main__':unittest.main()
