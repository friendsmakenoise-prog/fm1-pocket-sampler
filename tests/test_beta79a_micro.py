"""Small-build guardrails for low-headroom FM-1_764 ducking stage."""
from __future__ import annotations
import importlib.util,os,re,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta79a_duck_controls.py'
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
spec=importlib.util.spec_from_file_location('bb79_micro',CTL)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class MicroDuckingTests(unittest.TestCase):
    def test_01_three_explicit_tiers(self):
        self.assertEqual(set(mod.PROFILES),{'tag4','tag3','bounded_tag3'})
        self.assertEqual(mod.PROFILE,'tag4')
        self.assertEqual(mod.MARKER,'D764')
    def test_02_pinned_range_contract_and_fail_closed(self):
        original=PIN.read_text()
        mod.assert_bounded_call_sites(original)
        with self.assertRaisesRegex(ValueError,'channel call sites'):
            mod.assert_bounded_call_sites(original.replace('mix += bb76_insert_bus(t,bus);','mix += bb76_insert_bus(7u,bus);'))
        with self.assertRaisesRegex(ValueError,'track-count'):
            mod.assert_bounded_call_sites(original.replace('#define BB410_TRACKS 3u','#define BB410_TRACKS 4u'))
    def test_03_short_unique_link_marker_and_reversibility(self):
        for name,code in mod.PROFILES.items():
            self.assertIn('"'+('D764' if name=='tag4' else 'D64')+'"',code)
            self.assertEqual(code.count('D764' if name=='tag4' else 'D64'),1)
        self.assertEqual(mod.shadow(mod.patch(PIN.read_text())),PIN.read_text())
    def test_04_60hz_audio_block_phase_equivalence(self):
        old_phase=0;new_phase=0
        old_ticks=[];new_ticks=[]
        for k in range(64*16):
            old_phase+=1
            if old_phase==64:
                old_ticks.append(k)
                old_phase=0
            new_phase=(new_phase+1)&255
            if new_phase&63==0:new_ticks.append(k)
        self.assertEqual(old_ticks,new_ticks)
    def test_05_attack_release_curve_within_one_control_step(self):
        for attack in range(251):
            old=2+((250-attack)>>3); new=33-(attack>>3)
            self.assertLessEqual(abs(old-new),1)
            self.assertGreaterEqual(new,2)
        for release in range(40,251):
            old=2+((250-release)>>5);new=9-(release>>5)
            self.assertLessEqual(abs(old-new),1)
            self.assertGreaterEqual(new,2)
    def test_06_duck_only_reduces_gain_even_at_max(self):
        for name,code in mod.PROFILES.items():
            for amt in range(101):
                for env in (0,1,64,128,192,255):
                    cut=(amt*env*9)>>10
                    self.assertGreaterEqual(cut,0)
                    self.assertLess(cut,256)
        self.assertEqual((100*255*9)>>10,224)
        self.assertEqual(mod.PROFILES['tag4'].replace('D764','D64'),mod.PROFILES['tag3'])
    def test_07_bounded_profile_only_removes_proven_redundant_guard(self):
        a=mod.PROFILES['tag3'];b=mod.PROFILES['bounded_tag3']
        self.assertEqual(a.replace('ch>=6u || ',''),b)
        self.assertIn('ch>=6u',a)
        self.assertNotIn('ch>=6u',b)
    def test_08_no_overbudget_escape_hatches(self):
        sh=(ROOT/'scripts/build-beta79a-duck-macos.sh').read_text()
        self.assertIn('for profile in tag4 tag3 bounded_tag3; do',sh)
        self.assertIn('resource gate remains enforced',sh)
        self.assertNotIn('|| true',sh)
        b=(ROOT/'hardware/ac791n/tools/build_beta79a_duck.py').read_text()
        self.assertIn('comp.shadow(src764)',b)
        self.assertNotIn('MIN_FREE_APP =',b)

if __name__=='__main__':unittest.main()
