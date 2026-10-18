"""Beta 7.6.1 / FM-1_760: pinned, reversible signal-relative FX2 tests."""
from __future__ import annotations
import hashlib,importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm759_source.c'
CTL=ROOT/'hardware/ac791n/tools/beta761_crush_level_controls.py'
spec=importlib.util.spec_from_file_location('bb761',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

class RelativeCrusher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=BASE.read_text()
        cls.updated=ctl.patch(cls.original)

    def test_exact_audited_759_source(self):
        self.assertEqual(hashlib.sha256(BASE.read_bytes()).hexdigest(),ctl.PARENT_SHA)
        self.assertEqual(self.updated.count(ctl.MARKER),1)

    def test_reversible(self):
        self.assertEqual(ctl.shadow(self.updated),self.original)
        with self.assertRaisesRegex(ValueError,'audited FM-1_759'):
            ctl.patch(self.original+'\n')
        with self.assertRaisesRegex(ValueError,'marker/anchor'):
            ctl.shadow(self.original)

    def test_single_dsp_block_only(self):
        self.assertEqual(self.original.count(ctl.OLD),1)
        self.assertEqual(self.updated.count(ctl.NEW),1)
        self.assertEqual(self.original.replace(ctl.OLD,ctl.NEW,1),self.updated)

    def test_no_other_channel_route_changed(self):
        for call in ('bb76_insert_bus(4u,drum_bus)','bb76_insert_bus(t,bus)',
                     'bb76_insert_bus(3u,bb686_gain_sample((int64_t)s,0u))',
                     'bb76_insert_bus(5u,bass_bus)',
                     'return bb76_crush_sample(channel,bb75_filter_bus(channel,input));'):
            self.assertEqual(self.updated.count(call),self.original.count(call),call)

    def test_no_changes_to_filter_lfo_or_ui(self):
        for token in ('BB751 BASS LFO DEZIP 758','BB75 AUDIBLE SIX BUS FILTER LFO 757',
                      'BB741 DUCK SOURCE UI 756','BB731 DRUM SELECT FIRST 754',
                      'BB76 SIX BUS CRUSH INSERT 759', 'K3 CRUSH CHAR',
                      'FX2 CRUSH INSERT LIVE','bb74_crush[6]'):
            self.assertEqual(self.updated.count(token),self.original.count(token),token)

    def test_preserves_protocol_and_flash_ownership(self):
        for token in ('#include "bb72_project_sync.c"','#include "bb721_arp_bridge.c"',
                      'BBOY COMPLETE MUSICAL ARP 721','fl_erase(', 'ota_prog(',
                      'flash_write(', 'flash_erase('):
            self.assertEqual(self.updated.count(token),self.original.count(token),token)

    def test_dsp_bounded_no_heap_or_buffer(self):
        dsp=ctl.NEW
        for bad in ('malloc(', 'calloc(', 'realloc(', 'free(', 'float ', 'double ',
                    'fl_erase(', 'flash_write(', '__builtin_clz'):
            self.assertNotIn(bad,dsp)
        self.assertIn('static uint32_t bb761_peak[6]',dsp)
        self.assertIn('bb76_hold_frames=(uint8_t)(1u+(c*31u+50u)/100u)',dsp)

    def test_same_slot_bass_filter_and_arp(self):
        self.assertIn('channel==5u?bb751_bass_alpha_live:bb75_alpha[channel]',self.updated)
        self.assertEqual(self.updated.count('BB73_ARP_TRIGGER'),self.original.count('BB73_ARP_TRIGGER'))

    def test_compiled_actual_dsp_no_silent_notes(self):
        start=self.updated.index('/* Beta 7.5: first audible insert.')
        end=self.updated.index('/* Main-page ARP key opens',start)
        actual=self.updated[start:end]
        prog='''#include <stdint.h>
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
static int8_t bb74_filter[6];
static uint8_t bb74_crush[6],bb74_crush_character=62u;
static int32_t bb686_wave[2];
static uint8_t bb686_depth[2];
'''+actual+r'''
int main(void){
    int i; int64_t y; uint64_t active_sum=0;
    bb75_filter_prepare();bb76_crush_prepare();
    /* Transparent at FX2=0, including int64 over-range input. */
    for(i=0;i<6;i++){
      assert(bb76_insert_bus(i,123456789LL)==123456789LL);
      assert(bb76_insert_bus(i,-123456789LL)==-123456789LL);
    }
    /* Feed quiet FM-scale signal to the NEW fully-wet 4-bit crusher. In
     * old 759 the quantiser's 2^21 step would round this entire sound to 0. */
    bb74_crush[3]=100u;bb74_crush_character=100u;bb76_crush_prepare();
    assert(bb761_bits==4u && bb76_hold_frames==32u);
    for(i=0;i<4000;i++){
      int64_t input=((i/44)&1)?11000LL:-11000LL;
      y=bb76_insert_bus(3,input);
      assert(bb76_insert_bus(0,input)==input);
      if(i>1200) active_sum+=(uint64_t)(y<0?-y:y);
    }
    assert(bb761_peak[3]>=9000u);
    assert(bb76_wet[3]>32000u);
    assert(active_sum>4000000ULL); /* not muted */
    /* Maximum character must not require a 26-bit bus to be audible. */
    active_sum=0;
    for(i=0;i<2000;i++){
      int64_t input=(i&1)?3500000LL:-3500000LL;
      y=bb76_insert_bus(5,input); /* currently bypassed */
      assert(y==input);
      if(bb761_peak[5]>0)active_sum++;
    }
    assert(active_sum>0u);
    /* Zero character returns a high-resolution single-frame hold. */
    bb74_crush_character=0u;bb76_crush_prepare();
    assert(bb761_bits==16u && bb76_hold_frames==1u);
    for(i=0;i<1000;i++){
      int64_t input=(i&1)?11000LL:-11000LL;
      y=bb76_insert_bus(3,input);
      if(i>500)assert(y==input);
    }
    bb74_crush[3]=0u;
    for(i=0;i<1800;i++)y=bb76_insert_bus(3,(i&1)?23456LL:-23456LL);
    assert(bb76_wet[3]==0u && y==23456LL);
    /* Filter Bass LFO remains operative before crusher. */
    bb74_filter[5]=0;bb75_lfo_filter[0][1]=75;
    bb686_depth[0]=100;bb686_wave[0]=0;
    bb75_filter_prepare();assert(bb75_enabled[5]==1u);
    assert(bb76_insert_bus(5,12345LL)!=0LL);
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='bb761_native_') as td:
            p=Path(td);(p/'test.c').write_text(prog)
            built=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],capture_output=True,text=True)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            run=subprocess.run([str(p/'test')],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_mac_build_and_760_version_gates(self):
        b=(ROOT/'hardware/ac791n/tools/build_beta761_crush_level.py').read_text()
        sh=(ROOT/'scripts/build-beta761-crush-level-macos.sh').read_text()
        for token in ("TARGET='FM-1_760'",'PIN_759','levelfix.patch(src759)',
                      'levelfix.shadow(src760)','levelfix.shadow(full)',
                      'levelfix.MARKER','Beta761_CrushLevel_Review_Bundle.zip'):
            self.assertIn(token,b)
        for token in ('--stock "$STOCK"','--reference998 "$REF998"','--reference999 "$REF999"'):
            self.assertIn(token,sh)
        self.assertNotIn('build_beta76_crush_insert.py --stock',sh)

if __name__=='__main__':unittest.main()
