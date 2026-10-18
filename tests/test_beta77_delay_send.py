# FM-1 Beta7.7 FX1 delay: source pin, controls, native signal tests.
from __future__ import annotations
import hashlib,importlib.util,subprocess,tempfile,unittest,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONTROLS=ROOT/'hardware/ac791n/tools/beta77_delay_controls.py'
spec=importlib.util.spec_from_file_location('delay77',CONTROLS)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)
SOURCE=ROOT/'hardware/ac791n/baselines/bboy_fm761_source.c'

def native(code):
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'test.c'; exe=Path(t)/'test';p.write_text(code)
        r=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],capture_output=True,text=True)
        if r.returncode:raise AssertionError(r.stdout+r.stderr)
        r=subprocess.run([str(exe)],capture_output=True,text=True)
        if r.returncode:raise AssertionError(r.stdout+r.stderr)

class Delay77(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=SOURCE.read_text();cls.new=ctl.patch(cls.base)
    def test_01_pinned(self):
        self.assertEqual(ctl.sha(self.base),ctl.PARENT_SHA)
        with self.assertRaises(ValueError):ctl.patch(self.base+' ')
    def test_02_reversibility(self):
        self.assertEqual(ctl.shadow(self.new),self.base)
        self.assertEqual(self.new.count(ctl.MARKER),1)
    def test_03_only_allowed_diff(self):
        self.assertEqual(self.new,ctl.patch(self.base))
        self.assertEqual(len(ctl.CHANGES),5)
        for a,b in ctl.CHANGES:self.assertEqual(self.base.count(a),1)
    def test_04_six_inputs(self):
        self.assertIn('if(ch>=6u)return sample;',self.new)
        self.assertIn('bb74_delay[ch]',self.new)
        self.assertIn('bb77_delay_tap_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input)))',self.new)
    def test_05_other_dsp_source_unchanged(self):
        for label in ('BB761 ADAPTIVE CRUSH LEVEL 760','BB751 BASS LFO DEZIP 758','BB762 NAV LIVE RELEASE SEQ SAFE 761','BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.new.count(label),self.base.count(label))
        for illegal in ('fl_erase(', 'ota_prog(', 'flash_write('):
            self.assertEqual(self.new.count(illegal),self.base.count(illegal))
    def test_06_audio_integration(self):
        self.assertEqual(self.new.count('bb77_delay_begin();'),1)
        self.assertEqual(self.new.count('bb77_delay_mix((int64_t)s)'),1)
        self.assertEqual(self.new.count('bb77_delay_prepare(bb430_bpm);'),1)
    def test_07_existing_controls_protected(self):
        self.assertEqual(self.new.count('static void bb74_fx_press(uint32_t notes)'),self.base.count('static void bb74_fx_press(uint32_t notes)'))
        self.assertIn('bb74_feedback=32u',self.new)
        self.assertIn('bb74_delay_mode=2u',self.new)
        self.assertIn('bb74_delay[6]',self.new)
    def test_08_native_ulaw_delay_and_mute_tail(self):
        s=self.new
        st=s.index('/* Beta 7.7: shared six-bus FX1 delay send.')
        en=s.index('static int64_t bb76_insert_bus(',st)
        snippet=s[st:en]
        snippet=snippet.replace('static uint16_t bb430_bpm; /* inherited sequencer definition below */','static uint16_t bb430_bpm;')
        program='''#include <stdint.h>
#include <assert.h>
#include <stdio.h>
static uint8_t bb74_delay[6];
static uint8_t bb74_delay_mode=2u,bb74_feedback=32u;
'''+snippet+'''
static int64_t frame(int32_t *channels){
    int64_t dry=0;
    bb77_delay_begin();
    for(int c=0;c<6;c++){dry+=channels[c];bb77_delay_tap_bus((uint32_t)c,channels[c]);}
    return bb77_delay_mix(dry);
}
int main(void){
    int32_t channels[6]={0};
    bb430_bpm=120;
    bb77_delay_prepare(bb430_bpm);
    assert(bb77_frames>1300u && bb77_frames<1400u);
    assert(bb77_ulaw_decode(bb77_ulaw_encode(0))==0);
    assert(bb77_ulaw_decode(bb77_ulaw_encode(5000))>4000);
    /* No send => exact bypass; a nominally silent buffer has no echo. */
    channels[0]=700000;
    for(int k=0;k<24;k++)assert(frame(channels)==700000LL);
    bb74_delay[0]=100u;
    bb74_delay_mode=1u;bb77_delay_prepare(bb430_bpm);
    assert(bb77_frames==662u);
    channels[0]=4000000;
    for(int k=0;k<8;k++)frame(channels);
    channels[0]=0;
    int heard=0;
    for(int k=0;k<6000;k++){
        int64_t sample=frame(channels);
        if(sample>30000LL)heard=1;
    }
    assert(heard); /* a muted source's echo continues */
    /* six independent sends; no send on channel 1 means no injected signal */
    bb74_delay[0]=0u;
    bb74_delay[5]=100u;
    channels[5]=3000000;
    for(int k=0;k<8;k++)frame(channels);
    channels[5]=0;
    assert(bb77_active);
    bb74_delay_mode=3u;bb430_bpm=40u;bb77_delay_prepare(bb430_bpm);
    assert(bb77_clamped && bb77_frames==BB77_RING-1u);
    bb74_delay_mode=5u;bb430_bpm=240u;bb77_delay_prepare(bb430_bpm);
    assert(bb77_frames>=8u && bb77_frames<BB77_RING);
    return 0;
}
'''
        native(program)
    def test_09_memory_bound(self):
        self.assertIn('#define BB77_RING 3072u',self.new)
        self.assertIn('static uint8_t bb77_ring[BB77_RING]',self.new)
        self.assertNotIn('malloc(',ctl.CHANGES[0][1]);self.assertNotIn('calloc(',ctl.CHANGES[0][1])
    def test_10_runner_args(self):
        r=(ROOT/'scripts/build-beta77-delay-send-macos.sh').read_text()
        for arg in ('--stock','$STOCK','--reference998','$REF998','--reference999','$REF999'):
            self.assertIn(arg,r)
    def test_11_no_project_schema_change(self):
        self.assertIn('#include "bb72_project_sync.c"',self.new)
        self.assertEqual(self.base.count('#include "bb72_project_sync.c"'),self.new.count('#include "bb72_project_sync.c"'))
    def test_12_no_beat_repeat_dsp(self):
        self.assertIn('bb74_repeat_div',self.new)
        self.assertEqual(self.base.count('bb74_repeat_div'),self.new.count('bb74_repeat_div'))

if __name__=='__main__':unittest.main()
