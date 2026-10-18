"""Beta 7.6 / FM-1_759 pinned, reversible bitcrusher insert regression tests.

Runs the REAL audio functions from generated source in a native C program;
no device connection, firmware flashing, or synthetic rewrite of DSP tested.
"""
from __future__ import annotations
import hashlib,importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm758_source.c'
CTL=ROOT/'hardware/ac791n/tools/beta76_crusher_insert_controls.py'
spec=importlib.util.spec_from_file_location('bb76',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

class CrusherInsert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=BASE.read_text()
        cls.updated=ctl.patch(cls.parent)

    def test_pin_exact_hardware_proven_758(self):
        self.assertEqual(hashlib.sha256(BASE.read_bytes()).hexdigest(),ctl.PARENT_SHA)
        self.assertEqual(cls_marker_count(self.updated,ctl.MARKER),1)

    def test_changes_are_exact_and_reversible(self):
        self.assertEqual(ctl.shadow(self.updated),self.parent)
        with self.assertRaisesRegex(ValueError,'audited FM-1_758'):
            ctl.patch(self.parent+'\n')
        with self.assertRaisesRegex(ValueError,'marker missing'):
            ctl.shadow(self.parent)

    def test_only_expected_eight_source_edits(self):
        self.assertEqual(len(ctl.REPLACEMENTS),8)
        candidate=self.parent
        for old,new in ctl.REPLACEMENTS:
            self.assertEqual(candidate.count(old),1)
            candidate=candidate.replace(old,new,1)
        self.assertEqual(candidate,self.updated)

    def test_insert_is_per_bus_and_after_filter(self):
        for expected in (
            'bb76_insert_bus(4u,drum_bus)',
            'bb76_insert_bus(t,bus)',
            'bb76_insert_bus(3u,bb686_gain_sample((int64_t)s,0u))',
            'bb76_insert_bus(5u,bass_bus)',
            'return bb76_crush_sample(channel,bb75_filter_bus(channel,input));',
        ):
            self.assertEqual(self.updated.count(expected),1,expected)
        self.assertEqual(self.updated.count('bb76_crush_prepare();'),1)

    def test_preserves_ui_and_per_channel_configuration(self):
        for expected in ('bb74_crush[6]', 'BB74_CRUSH',
                         'bb74_crush_character', 'FX2 CRUSH',
                         'K3 CRUSH CHAR', 'bb74_layer==BB74_DELAY'):
            self.assertIn(expected,self.updated)
        self.assertIn('FX2 CRUSH INSERT LIVE',self.updated)
        self.assertIn('static uint8_t bb74_repeat_div',self.updated)

    def test_transport_and_recovery_are_untouched(self):
        for token in ('#include "bb72_project_sync.c"','#include "bb721_arp_bridge.c"',
                      'BB731 DRUM SELECT FIRST 754','BB74 MIXER FX UI FOUNDATION 755',
                      'BB741 DUCK SOURCE UI 756','BB75 AUDIBLE SIX BUS FILTER LFO 757',
                      'BB751 BASS LFO DEZIP 758','BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.updated.count(token),self.parent.count(token),token)
        for op in ('fl_erase(', 'fl_prog(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.updated.count(op),self.parent.count(op),op)

    def test_no_heap_or_audio_sample_buffers(self):
        start=self.updated.index('/* Beta 7.6: FX2 is a per-bus insert')
        end=self.updated.index('/* Main-page ARP key opens',start)
        code=self.updated[start:end]
        for forbidden in ('malloc(', 'calloc(', 'realloc(', 'free(', 'float ', 'double ',
                          'fl_erase(', 'ota_prog('):
            self.assertNotIn(forbidden,code)
        self.assertNotRegex(code,r'(?m)^\s*(?:int16_t|uint16_t|int32_t|uint32_t)\s+\w+\[[1-9]\d\d+\]')

    def test_proven_filter_code_includes_bass_smoothing_unchanged(self):
        old=self.parent[self.parent.index('/* Beta 7.5: first audible insert.'):self.parent.index('/* Main-page ARP key opens')]
        new=self.updated[self.updated.index('/* Beta 7.5: first audible insert.'):self.updated.index('/* Main-page ARP key opens')]
        self.assertIn(old, new) # old code remains verbatim; crusher appended after
        self.assertIn('channel==5u?bb751_bass_alpha_live:bb75_alpha[channel]',new)

    def test_real_dsp_compiles_and_executes(self):
        start=self.updated.index('/* Beta 7.5: first audible insert.')
        end=self.updated.index('/* Main-page ARP key opens',start)
        body=self.updated[start:end]
        program='''#include <stdint.h>
#include <assert.h>
#include <stdlib.h>
static int8_t bb74_filter[6];
static uint8_t bb74_crush[6],bb74_crush_character=62u;
static int32_t bb686_wave[2];
static uint8_t bb686_depth[2];
'''+body+r'''
int main(void){
    unsigned c;int i;int64_t original,wet,last;
    /* 0% settings preserve full-amplitude dry, positive and negative buses. */
    bb75_filter_prepare();bb76_crush_prepare();
    for(c=0;c<6;c++){
      assert(bb76_insert_bus(c,9876543LL)==9876543LL);
      assert(bb76_insert_bus(c,-9876543LL)==-9876543LL);
      assert(bb76_insert_bus(c,123456789LL)==123456789LL);
    }
    /* Applying crush only to Bass cannot affect A, or other channels. */
    bb74_crush[5]=100u;bb74_crush_character=100u;bb76_crush_prepare();
    assert(bb76_shift==21u && bb76_hold_frames==8u);
    wet=0;for(i=0;i<1600;i++){
        original=(i&1)?13000000LL:-13000000LL;
        last=bb76_insert_bus(5,original);
        assert(bb76_insert_bus(0,original)==original);
        if(i>100 && last!=original)wet++;
    }
    assert(wet>100u && bb76_wet[5]>32000u);
    /* Global character impacts held-frame rate & quantizer resolution. */
    bb74_crush_character=0u;bb76_crush_prepare();
    assert(bb76_shift==10u && bb76_hold_frames==1u);
    /* Live turn-off is click-smoothed, eventually completely bit-transparent. */
    bb74_crush[5]=0u;
    for(i=0;i<1300;i++)last=bb76_insert_bus(5,(i&1)?10000123LL:-10000123LL);
    assert(bb76_wet[5]==0u && last==10000123LL);
    /* When off, all six channels return exact unmodified input. */
    for(c=0;c<6;c++)assert(bb76_insert_bus(c,54321LL)==54321LL);
    /* LFO Bass LP still runs through insert without replacing its filter. */
    bb74_filter[5]=0;bb75_lfo_filter[0][1]=80;
    bb686_depth[0]=100;bb686_wave[0]=0;
    bb75_filter_prepare();
    assert(bb75_enabled[5]==1u);
    assert(bb76_insert_bus(5,2500000LL)!=0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='bb76_native_') as td:
            p=Path(td);(p/'dsp.c').write_text(program)
            cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(p/'dsp.c'),'-o',str(p/'dsp')]
            built=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            run=subprocess.run([str(p/'dsp')],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_builder_has_verified_lineage_and_cli_reference_arguments(self):
        build=(ROOT/'hardware/ac791n/tools/build_beta76_crush_insert.py').read_text()
        sh=(ROOT/'scripts/build-beta76-crush-insert-macos.sh').read_text()
        for token in ('PIN_758','crush.patch(src758)','crush.shadow(src759)',
                      'crush.shadow(full)',"TARGET='FM-1_759'",'Beta76_CrushInsert_Review_Bundle.zip'):
            self.assertIn(token,build)
        for token in ('--stock "$STOCK"','--reference998 "$REF998"','--reference999 "$REF999"'):
            self.assertIn(token,sh)

def cls_marker_count(text,marker):return text.count(marker)
if __name__=='__main__':unittest.main()
