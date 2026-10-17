"""Beta 7.5 source lineage, native DSP/LFO, and FX UI safety regression tests."""
from __future__ import annotations
import hashlib,importlib.util,subprocess,tempfile,unittest,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONTROLS=ROOT/'hardware/ac791n/tools/beta75_filter_lfo_controls.py'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm756_source.c'
spec=importlib.util.spec_from_file_location('beta75_filter',CONTROLS)
fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)

class Beta75(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=BASE.read_text()
        cls.output=fx.patch(cls.base)

    def test_pinned_fm756_source(self):
        self.assertEqual(fx.sha(self.base),fx.PARENT_SHA)
        self.assertEqual(self.output.count(fx.MARKER),1)

    def test_exact_inverse(self):
        self.assertEqual(fx.shadow(self.output),self.base)
        with self.assertRaisesRegex(ValueError,'pinned'):
            fx.patch(self.base+'\n')

    def test_no_flash_or_project_format_edits(self):
        for token in ('fl_erase(','ota_prog(','fl_prog(','flash_write(','flash_erase(',
                      'bb72_project_sync.c','bb71_project_format.h'):
            self.assertEqual(self.output.count(token),self.base.count(token),token)

    def test_persistent_musical_identity_retained(self):
        for marker in ('BB731 DRUM SELECT FIRST 754','BB74 MIXER FX UI FOUNDATION 755',
                       'BB741 DUCK SOURCE UI 756','DUAL SHARED LFO VOLUME ROUTING 991',
                       'BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.output.count(marker),self.base.count(marker),marker)

    def test_only_expected_audio_functions_modified(self):
        for signature in ('static void bb52_select(uint32_t pad)',
                          'static void bb430_seq_keys(uint32_t notes)',
                          'static void bb440_cycle_rec_mode(void)',
                          'static uint32_t bb65_arp_pick(uint32_t held)'):
            self.assertIn(signature,self.output)
            a=self.base.index(signature)
            b=self.output.index(signature)
            self.assertEqual(self.base[a:a+100],self.output[b:b+100])

    def test_all_six_filters_on_separate_bus(self):
        for marker in ('bb75_filter_bus(t,bus)','bb75_filter_bus(4u,drum_bus)',
                       'bb75_filter_bus(3u,bb686_gain_sample(',
                       'bb75_filter_bus(5u,bass_bus)'):
            self.assertIn(marker,self.output)
        self.assertIn('bb75_filter_prepare();',self.output)
        self.assertEqual(self.output.count('bb75_filter_prepare();'),1)

    def test_lfo_route_and_ui(self):
        self.assertIn('K3 FM FILT K4 BASS FILT',self.output)
        self.assertIn('bb75_lfo_filter[n][0]',self.output)
        self.assertIn('bb75_lfo_filter[n][1]',self.output)
        self.assertIn('AUDIBLE LP / OPEN / HP - LFO',self.output)

    def test_no_heap_or_new_samples(self):
        segment=self.output.split('/* Beta 7.5: first audible insert.',1)[1].split('/* Main-page ARP',1)[0]
        for forbidden in ('malloc(', 'calloc(', 'free(', 'fl_write(', 'ota_prog(', 'float', 'double'):
            self.assertNotIn(forbidden,segment)

    def test_native_filter_dsp(self):
        start=self.output.index('/* Beta 7.5: first audible insert.')
        end=self.output.index('/* Main-page ARP key opens',start)
        body=self.output[start:end]
        harness='''#include <stdint.h>
#include <assert.h>
#include <stdlib.h>
#define BB75_WARN_UNUSED(x) ((void)(x))
static int8_t bb74_filter[6];
static int32_t bb686_wave[2];
static uint8_t bb686_depth[2];
'''+body+'''
int main(void){
    int i;
    int64_t dry=0;
    /* Identity on all six buses, including values beyond 24 bit. */
    for(i=0;i<6;i++){
        dry=0x07fffffffLL - i;
        assert(bb75_filter_bus((uint32_t)i,dry)==dry);
        assert(bb75_filter_bus((uint32_t)i,-dry)==-dry);
    }
    /* FM high-frequency energy is attenuated by the low-pass. */
    bb74_filter[3]=-100;
    bb75_filter_prepare();
    assert(bb75_mode[3]==1 && bb75_enabled[3]);
    for(i=0;i<1600;i++)dry=bb75_filter_bus(3,i&1?400000:-400000);
    assert(llabs(dry)<80000);
    /* Bass HP removes DC: after convergence sustained DC must vanish. */
    bb74_filter[5]=100;
    bb75_filter_prepare();
    assert(bb75_mode[5]==2 && bb75_enabled[5]);
    for(i=0;i<1600;i++)dry=bb75_filter_bus(5,400000);
    assert(llabs(dry)<20000);
    /* Independent channel state, with bypass always bit-identical. */
    assert(bb75_filter_bus(1,123456789)==123456789);
    /* Changing a channel to OPEN keeps a finite fade and settles to dry. */
    bb74_filter[3]=0;
    bb75_filter_prepare();
    for(i=0;i<1000;i++)dry=bb75_filter_bus(3,45000);
    assert(llabs(dry-45000)<200);
    /* Existing LFO A/B depth & rate/wave source influence FM cutoff. */
    bb74_filter[3]=-60;
    bb686_depth[0]=100;bb75_lfo_filter[0][0]=100;
    bb686_wave[0]=-127;bb75_filter_prepare();
    assert(bb75_alpha[3]==bb75_lp_coeff[20]);
    bb686_wave[0]=127;bb75_filter_prepare();
    assert(!bb75_enabled[3]);
    /* Bass is independent: FM LFO routing never touches its filter. */
    assert(bb75_enabled[5]);
    bb75_lfo_filter[0][1]=-100;bb686_wave[0]=127;
    bb75_filter_prepare();
    assert(bb75_alpha[5]!=bb75_hp_coeff[20] || !bb75_enabled[5]);
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='bb75_filter_native_') as tmp:
            t=Path(tmp);src=t/'filter.c';exe=t/'filter'
            src.write_text(harness)
            cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)]
            res=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(res.returncode,0,res.stdout+res.stderr)
            res=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(res.returncode,0,res.stdout+res.stderr)

    def test_build_launcher_passes_paths(self):
        script=(ROOT/'scripts/build-beta75-filter-lfo-macos.sh').read_text()
        for value in ('--stock "$STOCK"','--reference998 "$REF998"','--reference999 "$REF999"'):
            self.assertIn(value,script)

if __name__=='__main__':unittest.main()
