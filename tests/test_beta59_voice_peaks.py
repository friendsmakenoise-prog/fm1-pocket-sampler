"""Beta 5.9 source/regression and compiled-C telemetry tests.

The tests never write flash and do not require JieLi toolchain. When the full
Mac repository is present, they additionally exercise the real inherited
Beta55 six-op DSP source fragments.
"""
from __future__ import annotations
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path
import test_beta58_six_voice_cpu as t58

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/build_beta59.py'


def get_source59():
    ns58=t58.extract_patch()
    class Fake58:
        func=staticmethod(t58.func)
        edit=staticmethod(t58.edit)
        @staticmethod
        def validate_source(s):
            ns58['validate_source'](s)
    for field in ('RENDER_SIG','ALLOC_SIG','OFF_SIG','PRIOR_SIG','AUDIO_STOP',
                  'PERF_RENDER','PERF_CONTROLS','DRUM_CLEAR','DRUM_TAKE',
                  'DRUM_WAIT','DRUM_DISPATCH','FM_REC','CHORD_SIG'):
        setattr(Fake58,field,ns58[field])
    class Fake56:
        definition_bounds=staticmethod(t58.bounds)
    tree=ast.parse(SCRIPT.read_text())
    ns={'b58':Fake58,'b56':Fake56}
    selected={'PRODUCT','PEAK_HELPER','PROMOTE','RENDER_SIG','ALLOC_SIG',
              'OFF_SIG','PRIOR_SIG','AUDIO_STOP','PERF_RENDER','PERF_CONTROLS',
              'PROTECTED'}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in selected:
                exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(SCRIPT),'exec'),ns)
    fns={'once','func','edit','patch_source','validate_source'}
    parts=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in fns]
    if {n.name for n in parts}!=fns:raise AssertionError('Beta59 source functions missing')
    exec(compile(ast.fix_missing_locations(ast.Module(body=parts,type_ignores=[])),str(SCRIPT),'exec'),ns)
    return ns


def prior_source(real=False):
    src=t58.extract_patch()['patch_source'](t58.fixture(real=real))
    # Both fixture flavours deliberately contain only selected Beta55 DSP
    # fragments, not the complete app. The full generated firmware DOES have
    # bb_audio_service(), which Beta59 must preserve byte-for-byte. Provide a
    # TEST-ONLY empty body for both synthetic and Mac source-fragment fixtures.
    # Previously this stub was added only when real=False: on the Mac, the
    # protected-function verifier then correctly stopped on a missing body.
    audio_sig='static __attribute__((noinline,used)) void bb_audio_service(void)'
    if audio_sig in src:
        raise AssertionError('Beta59 fixture unexpectedly defines audio service')
    src+='\n'+audio_sig+'{}\n'
    return src


def restore_function(src,sig,old):
    a,b=t58.bounds(src,sig)
    return src[:a]+old+src[b:]


class Beta59VoicePeaksTests(unittest.TestCase):
    def setUp(self):
        self.ns=get_source59()
        self.before=prior_source()
        self.after=self.ns['patch_source'](self.before)

    def test_mac_and_synthetic_fixtures_include_one_protected_audio_service(self):
        # Regression for the Mac-only failure: Beta55 fragments do not contain
        # the complete bb_audio_service() function. Do not weaken PROTECTED.
        sig='static __attribute__((noinline,used)) void bb_audio_service(void)'
        for real in (False,True):
            fixture=prior_source(real=real)
            self.assertEqual(fixture.count(sig),1)
            self.assertEqual(t58.func(fixture,sig),sig+'{}')
            upgraded=self.ns['patch_source'](fixture)
            self.assertEqual(t58.func(upgraded,sig),t58.func(fixture,sig))

    def test_identity_diagnostics_and_limits(self):
        s=self.after
        self.assertIn('FM-1_963',s)
        self.assertNotIn('FM-1_962',s)
        self.assertEqual(s.count('"FM SIX VOICE PEAK 963"'),1)
        self.assertIn('#define BB55_POLY_VOICES 6u',s)
        self.assertIn('"128 PRESETS - 6 VOICE FM"',s)
        self.assertIn('bb59_peak_active,bb59_peak_held',s)
        self.ns['validate_source'](s)

    def test_each_64_frame_render_block_samples_peaks(self):
        r=t58.func(self.after,self.ns['RENDER_SIG'])
        self.assertEqual(r.count('bb59_track_voice_peaks(active);'),1)
        self.assertLess(r.index('bb59_track_voice_peaks(active);'),r.index('for(i=0u;i<BB_MSFA_N;i++,pos++)'))
        self.assertIn('bb_msfa_voice_active(&bb58_voice5)',r)
        self.assertIn('bb_msfa_voice_active(&bb58_voice6)',r)

    def test_k1_resets_all_3_peak_meters_at_once(self):
        c=t58.func(self.after,self.ns['PERF_CONTROLS'])
        self.assertIn('bb_fm_peak_us=0u;bb59_peak_active=0u;bb59_peak_held=0u;',c)
        ui=t58.func(self.after,self.ns['PERF_RENDER'])
        for tag in ('"VPEK"','"HPEK"','"FMUS"','uint32_t us=bb_fm_peak_us;'):
            self.assertIn(tag,ui)

    def test_critical_audio_and_recording_paths_exactly_preserved(self):
        for sig in self.ns['PROTECTED']:
            self.assertEqual(t58.func(self.before,sig),t58.func(self.after,sig),sig)
        self.assertIn('if(track==BB430_TRACK_DR)bb57_clear_selected_drum();',t58.func(self.after,self.ns['b58'].DRUM_TAKE))
        self.assertIn('bb56_four_lowest(bb49_chord_pool(physical))',t58.func(self.after,self.ns['b58'].CHORD_SIG))
        self.assertIn('bb49_two_lowest(bb49_chord_pool(physical))',t58.func(self.after,self.ns['b58'].FM_REC))

    def test_only_the_3_permitted_C_functions_and_telemetry_helper_change(self):
        restored=self.after
        for sig in (self.ns['RENDER_SIG'],self.ns['PERF_RENDER'],self.ns['PERF_CONTROLS']):
            restored=restore_function(restored,sig,t58.func(self.before,sig))
        restored=restored.replace(self.ns['PEAK_HELPER']+'\n','',1)
        for old,new in self.ns['PROMOTE']:
            restored=restored.replace(new,old)
        restored=restored.replace('FM-1_963','FM-1_962')
        self.assertEqual(restored,self.before)

    def test_invalid_prior_build_and_reapplication_fail_closed(self):
        with self.assertRaises(SystemExit):
            self.ns['patch_source'](self.before.replace('"BBOY STARTUP 962"','"BBOY STARTUP 961"'))
        with self.assertRaises(SystemExit):self.ns['patch_source'](self.after)

    def test_missing_activity_anchor_fails_closed(self):
        broken=self.before.replace('               (uint32_t)bb_msfa_voice_active(&bb58_voice6);',
                                   '               (uint32_t)bb_msfa_voice_active(&bb58_voice6)')
        with self.assertRaises(SystemExit):self.ns['patch_source'](broken)

    def test_native_C_voice_peaks_separate_release_tails_from_held_pitches(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:self.skipTest('native C compiler not installed')
        helper=self.ns['PEAK_HELPER']
        code='''#include <stdint.h>\n#include <assert.h>\n'''+'''
#define BB55_POLY_VOICES 6u
static uint8_t bb55_key[BB55_POLY_VOICES]={255,255,255,255,255,255};
'''+helper+'''
int main(void){
  bb59_track_voice_peaks(0u);
  assert(bb59_peak_active==0u && bb59_peak_held==0u);
  bb55_key[0]=0u;bb55_key[1]=1u;bb55_key[2]=2u;bb55_key[3]=3u;
  bb59_track_voice_peaks(6u); /* release tails in slots 5 & 6 */
  assert(bb59_peak_active==6u && bb59_peak_held==4u);
  bb55_key[4]=4u;bb55_key[5]=5u;
  bb59_track_voice_peaks(6u);
  assert(bb59_peak_active==6u && bb59_peak_held==6u);
  for(uint32_t i=0;i<BB55_POLY_VOICES;i++)bb55_key[i]=255u;
  bb59_track_voice_peaks(2u);
  assert(bb59_peak_active==6u && bb59_peak_held==6u);
  bb59_peak_active=0u;bb59_peak_held=0u;
  bb59_track_voice_peaks(1u);
  assert(bb59_peak_active==1u && bb59_peak_held==0u);
  bb59_track_voice_peaks(99u);
  assert(bb59_peak_active==6u && bb59_peak_held==0u);
  return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'test.c';out=Path(d)/'test';src.write_text(code)
            comp=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',str(src),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(comp.returncode,0,comp.stdout+comp.stderr)
            run=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_actual_Beta55_source_mac_if_available(self):
        if not t58.old_fragments():self.skipTest('real Beta55 source is on the Mac')
        actual=prior_source(real=True)
        upgraded=self.ns['patch_source'](actual)
        self.assertIn('bb59_track_voice_peaks(active);',t58.func(upgraded,self.ns['RENDER_SIG']))
        self.assertEqual(t58.func(upgraded,self.ns['ALLOC_SIG']),t58.func(actual,self.ns['ALLOC_SIG']))

if __name__=='__main__':unittest.main()
