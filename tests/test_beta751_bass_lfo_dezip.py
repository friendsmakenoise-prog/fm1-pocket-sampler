"""FM-1_758 Bass LFO dezipper regression and native audio-buffer tests.
No hardware writes; pinned generated-source lineage.
"""
from __future__ import annotations
import hashlib,importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm757_source.c'
CTL=ROOT/'hardware/ac791n/tools/beta751_bass_lfo_dezip_controls.py'
spec=importlib.util.spec_from_file_location('beta751',CTL)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class Beta751(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=BASE.read_text()
        cls.after=mod.patch(cls.before)

    def test_exact_audited_parent(self):
        self.assertEqual(hashlib.sha256(BASE.read_bytes()).hexdigest(),mod.PARENT_SHA)
        self.assertEqual(self.after.count(mod.MARKER),1)

    def test_reversible_and_fail_closed(self):
        self.assertEqual(mod.shadow(self.after),self.before)
        with self.assertRaisesRegex(ValueError,'independently audited'):
            mod.patch(self.before+'\n')

    def test_three_exact_edits_only(self):
        self.assertEqual(len(mod.REPLACEMENTS),3)
        candidate=self.before
        for old,new in mod.REPLACEMENTS:
            self.assertEqual(candidate.count(old),1)
            candidate=candidate.replace(old,new,1)
        self.assertEqual(candidate,self.after)

    def test_project_transport_unchanged(self):
        for symbol in ('bb72_project_sync.c','bb71_project_format.h',
                       'BB731 DRUM SELECT FIRST 754','BB74 MIXER FX UI FOUNDATION 755',
                       'BB741 DUCK SOURCE UI 756','BB75 AUDIBLE SIX BUS FILTER LFO 757',
                       'BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.after.count(symbol),self.before.count(symbol),symbol)
        for op in ('fl_erase(', 'fl_prog(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.after.count(op),self.before.count(op),op)

    def test_bass_only_coeff_slew(self):
        self.assertIn('if(channel==5u){',self.after)
        self.assertIn('channel==5u?bb751_bass_alpha_live:bb75_alpha[channel]',self.after)
        self.assertEqual(self.after.count('bb75_filter_bus(5u,bass_bus)'),1)
        self.assertEqual(self.after.count('bb75_filter_bus(3u,bb686_gain_sample('),1)
        self.assertEqual(self.after.count('bb75_filter_bus(t,bus)'),1)
        self.assertEqual(self.after.count('bb75_filter_bus(4u,drum_bus)'),1)

    def test_no_extra_audio_buffers(self):
        snippet=self.after.split('static uint16_t bb751_bass_alpha_live;',1)[1].split('/* Main-page ARP',1)[0]
        for forbidden in ('malloc(', 'calloc(', 'free(', 'fl_erase(', 'ota_prog('):
            self.assertNotIn(forbidden,snippet)
        self.assertNotRegex(snippet,r'(?m)^\s*(?:float|double)\s+[a-zA-Z_]')

    def test_mixer_and_arp_handlers_identical(self):
        for sig in ('static void bb52_select(uint32_t pad)',
                    'static void bb430_seq_keys(uint32_t notes)',
                    'static uint32_t bb65_arp_pick(uint32_t held)',
                    'static void bb74_fx_press(uint32_t notes)'):
            self.assertEqual(self.after[self.after.index(sig):self.after.index(sig)+180],
                             self.before[self.before.index(sig):self.before.index(sig)+180])

    def test_compiles_real_filter_and_modulation_c(self):
        start=self.after.index('/* Beta 7.5: first audible insert.')
        end=self.after.index('/* Main-page ARP key opens',start)
        body=self.after[start:end]
        # The struct array is introduced just before the Beta75 comment.
        header='''#include <stdint.h>\n#include <stdlib.h>\n#include <assert.h>\n#include <limits.h>\n
static int8_t bb74_filter[6];
static int32_t bb686_wave[2];
static uint8_t bb686_depth[2];
static uint16_t bb751_bass_alpha_live;
'''
        # Source snippet includes BB751 marker and exact Beta75 function bodies.
        program=header+body+r'''
static void prep(int wave){bb686_wave[0]=wave;bb75_filter_prepare();}
int main(void){
    unsigned c;int i;
    int64_t out;
    for(c=0;c<6;c++){
       assert(bb75_filter_bus(c,123456789LL)==123456789LL);
       assert(bb75_filter_bus(c,-123456789LL)==-123456789LL);
    }
    /* Bass OPEN with routing amount zero remains exactly bypassed. */
    bb686_depth[0]=100;bb75_lfo_filter[0][1]=0;
    prep(127);assert(!bb75_enabled[5]);
    /* Newly routed sine: filter stays enabled for -127, 0, +127.
     * Old implementation disabled at -127, producing a 2x-LFO wet switch. */
    bb75_lfo_filter[0][1]=100;
    prep(-127);assert(bb75_enabled[5] && bb75_mode[5]==1 && bb75_alpha[5]==bb75_lp_coeff[0]);
    prep(0);assert(bb75_enabled[5] && bb75_mode[5]==1);
    assert(bb75_alpha[5]==bb75_lp_coeff[10]);
    prep(127);assert(bb75_enabled[5] && bb75_mode[5]==1 && bb75_alpha[5]==bb75_lp_coeff[20]);
    /* Audio-rate coefficient slews, never jumps directly to new target. */
    out=bb75_filter_bus(5,400000);
    assert(bb751_bass_alpha_live>0 && bb751_bass_alpha_live<bb75_alpha[5]);
    for(i=0;i<1600;i++)out=bb75_filter_bus(5,(i&1)?400000:-400000);
    assert(bb751_bass_alpha_live==bb75_alpha[5]);
    /* Reverse modulation polarity preserves stable low-pass family. */
    bb75_lfo_filter[0][1]=-100;
    prep(127);assert(bb75_enabled[5] && bb75_mode[5]==1 && bb75_alpha[5]==bb75_lp_coeff[0]);
    prep(-127);assert(bb75_enabled[5] && bb75_alpha[5]==bb75_lp_coeff[20]);
    /* Manual HP remains HP, including moments when LFO pushes it to OPEN. */
    bb74_filter[5]=30;bb75_lfo_filter[0][1]=100;
    prep(-127);assert(bb75_enabled[5] && bb75_mode[5]==2 && bb75_alpha[5]==bb75_hp_coeff[0]);
    prep(127);assert(bb75_enabled[5] && bb75_mode[5]==2);
    /* Unrelated FM routing unchanged: legacy FM still bypasses at mod trough. */
    bb74_filter[3]=0;bb75_lfo_filter[0][0]=100;
    prep(0);assert(!bb75_enabled[3]);
    prep(127);assert(bb75_enabled[3] && bb75_mode[3]==1);
    /* Zeroing depth deactivates modulation without affecting manual filter. */
    bb686_depth[0]=0;bb74_filter[5]=0;
    prep(127);assert(!bb75_enabled[5]);
    for(i=0;i<1200;i++)out=bb75_filter_bus(5,(i&1)?35000:-35000);
    assert(bb75_wet[5]==0 && out==35000);
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='bb751_native_') as td:
            p=Path(td);(p/'f.c').write_text(program)
            compile=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(p/'f.c'),'-o',str(p/'f')],capture_output=True,text=True)
            self.assertEqual(compile.returncode,0,compile.stdout+compile.stderr)
            run=subprocess.run([str(p/'f')],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_build_launcher_args(self):
        sh=(ROOT/'scripts/build-beta751-bass-lfo-dezip-macos.sh').read_text()
        for s in ('--stock "$STOCK"','--reference998 "$REF998"','--reference999 "$REF999"'):
            self.assertIn(s,sh)

    def test_builder_uses_proven_chain(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta751_bass_lfo_dezip.py').read_text()
        for t in ('fix.shadow(src758)','fix.shadow(src)','fix.shadow(full)',
                  'pin', 'Beta751_BassLfoDezip_Review_Bundle.zip'):
            if t=='pin':self.assertIn('PIN_757',s)
            else:self.assertIn(t,s)

if __name__=='__main__':unittest.main()
