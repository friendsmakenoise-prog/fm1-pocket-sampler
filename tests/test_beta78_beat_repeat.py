"""FM-1 Beta 7.8: source-pinned audio repeat and audio-kernel regression tests."""
from __future__ import annotations
import importlib.util,re,subprocess,tempfile,unittest,shutil,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta78_beat_repeat_controls.py'
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm762_source.c'
spec=importlib.util.spec_from_file_location('bb78_repeat',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def native(program):
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/'repeat.c';binary=Path(tmp)/'repeat';src.write_text(program)
        build=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(src),'-o',str(binary)],capture_output=True,text=True)
        if build.returncode:raise AssertionError('Native compile: '+build.stderr)
        run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=20)
        if run.returncode:raise AssertionError('Native execution: '+run.stdout+' '+run.stderr)

def dsp_source(updated):
    first=updated.index('/* Beta 7.7: shared six-bus FX1 delay send.')
    last=updated.index('static int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{',first)
    return updated[first:last]

class BeatRepeat78(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=PIN.read_text(encoding='utf-8')
        cls.source=ctl.patch(cls.parent)

    def test_01_audited_762_parent(self):
        self.assertEqual(ctl.sha(self.parent),ctl.PARENT_SHA)
        with self.assertRaisesRegex(ValueError,'FM-1_762'):ctl.patch(self.parent+'\n')

    def test_02_reversible_delta(self):
        self.assertEqual(ctl.shadow(self.source),self.parent)
        self.assertEqual(self.source.count(ctl.MARKER),1)

    def test_03_unique_exact_anchors(self):
        self.assertEqual(len(ctl.CHANGES),11)
        for before,after in ctl.CHANGES:
            self.assertEqual(self.parent.count(before),1)
            self.assertEqual(self.source.count(after),1)

    def test_04_existing_mixer_upper_keys(self):
        self.assertIn('static const uint8_t repeat_key[4]={21u,23u,24u,26u};',self.source)
        self.assertIn('static const uint8_t mute_key[5]={0u,2u,4u,6u,7u};',self.source)
        self.assertEqual(self.source.count('static void bb53_mixer_keys(uint32_t notes)'),self.parent.count('static void bb53_mixer_keys(uint32_t notes)'))
        self.assertIn('bb74_repeat_div=held;',self.source)

    def test_05_existing_delay_not_edited(self):
        a=self.parent[self.parent.index('static int64_t bb77_delay_mix('):self.parent.index('static int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{')]
        b=self.source[self.source.index('static int64_t bb77_delay_mix('):self.source.index('/* Beta 7.8: upper right')]
        self.assertEqual(a.rstrip(),b.rstrip())

    def test_06_fm_and_bass_core_not_changed(self):
        for marker in ('BB77 SHARED FX1 ULAW DELAY 762','BB762 NAV LIVE RELEASE SEQ SAFE 761','BB761 ADAPTIVE CRUSH LEVEL 760','BB751 BASS LFO DEZIP 758','BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.parent.count(marker),self.source.count(marker))
        for call in ('fl_erase(', 'ota_prog(', 'flash_write(', 'malloc(', 'calloc('):
            self.assertEqual(self.parent.count(call),self.source.count(call))

    def test_07_no_sequencer_rewind_or_beat_write(self):
        new=''.join(b for a,b in ctl.CHANGES)
        for forbidden in ('bb440_transport_tick=', 'bb430_seq_step=', 'bb430_seq_stop(', 'bb430_seq_start('):
            self.assertNotIn(forbidden,new)
        self.assertIn('bb78_output_mix((int64_t)s)',self.source)

    def test_08_tempo_lengths_and_memory(self):
        new=ctl.REPEAT_DSP
        self.assertIn('2646000u/bpm',new)
        self.assertIn('BB77_RING',new)
        self.assertNotIn('static uint8_t bb78_ring[',new)
        self.assertIn('bb78_start(division,bpm);',new)
        self.assertIn('bb78_finish();',new)

    def test_09_native_audio_processing(self):
        snippet=dsp_source(self.source)
        program=r'''#include <stdint.h>
#include <assert.h>
#include <stdio.h>
/* No page declarations from test scaffolding: firmware owns them. */
static uint8_t bb74_repeat_div;
static uint8_t bb74_delay[6],bb74_delay_mode=2u,bb74_feedback=32u;
'''+snippet+r'''
static int64_t tick(int64_t signal){
    bb77_delay_begin();
    return bb78_output_mix(signal);
}
int main(void){
    bb430_page=BB430_PAGE_MIXER;
    bb430_bpm=120u;
    bb77_delay_prepare(bb430_bpm);
    /* No repeat and no delay send is an *exact* dry bypass. */
    for(int i=0;i<200;i++) assert(tick(2000000LL)==2000000LL);
    assert(bb78_audio_frames(120u,1u)==22050u);
    assert(bb78_audio_frames(120u,2u)==11025u);
    assert(bb78_audio_frames(120u,3u)==5512u);
    assert(bb78_audio_frames(120u,4u)==2756u);
    /* Fastest key: capture next 1/32 subdivision then replay it. */
    bb74_repeat_div=4u;
    tick(1000000LL);
    assert(bb78_state==1u && bb78_mode==4u && bb78_frames<BB77_RING);
    while(bb78_state==1u)tick(1000000LL);
    assert(bb78_state==2u && bb78_written==bb78_frames);
    for(int i=0;i<1000;i++)tick(-2000000LL);
    /* Live audio has changed but captured +1m signal remains positive. */
    assert(tick(-2000000LL)>0);
    /* Faster-to-slower length needs a new capture, shorter uses prior tail. */
    bb74_repeat_div=3u;
    tick(1000000LL);
    assert(bb78_state==1u && bb78_mode==3u);
    while(bb78_state==1u)tick(1000000LL);
    bb74_repeat_div=4u;
    tick(1000000LL);
    assert(bb78_state==2u && bb78_play_frames<bb78_written && bb78_from>0u);
    /* Releasing never stops the sequencer and clears the ring before delay. */
    bb74_repeat_div=0u;
    for(int i=0;i<100;i++)tick(333333LL);
    assert(bb78_state==0u && bb78_mode==0u && bb77_active==0u);
    for(unsigned i=0u;i<BB77_RING;i++)assert(bb77_ring[i]==0u);
    assert(tick(123456LL)==123456LL);
    /* Quarter-note at minimum BPM still keeps its duration via decimation. */
    bb430_bpm=40u;bb74_repeat_div=1u;
    tick(1000000LL);
    assert(bb78_decim>8u && bb78_frames<BB77_RING);
    assert(bb78_decim*bb78_frames>=66000u);
    /* Leaving the mixer releases repeat, even if a key state lingers. */
    bb430_page=0u;
    for(int i=0;i<100;i++)tick(0);
    assert(bb78_state==0u);
    /* Reference FX1 delay code is preserved and responds normally again. */
    bb74_delay[0]=100u;
    bb77_delay_begin();bb77_delay_tap_bus(0u,4000000LL);
    assert(bb77_active==1u);
    return 0;
}
'''
        native(program)

    def test_09b_page_definitions_are_visible_before_audio_callback(self):
        a=self.source
        callback=a.index('static int64_t bb78_output_mix(int64_t dry)')
        self.assertLess(a.index('#define BB430_PAGE_MIXER 4u'),callback)
        self.assertLess(a.index('static uint8_t bb430_page;'),callback)
        self.assertEqual(a.count('#define BB430_PAGE_MIXER 4u'),1)
        self.assertEqual(a.count('static uint8_t bb430_page;'),1)
        self.assertIn('/* BB430_PAGE_MIXER hoisted above BB78 audio callback */',a)
        self.assertIn('/* bb430_page hoisted above BB78 audio callback */',a)
        self.assertGreater(self.parent.index('#define BB430_PAGE_MIXER 4u'),callback)

    def test_09c_audio_scope_native_without_injected_page_identifiers(self):
        # The former test stubs accidentally hid the exact two clang errors.
        fragment=dsp_source(self.source)
        program=(
            '#include <stdint.h>\n#include <assert.h>\n'
            'static uint8_t bb74_repeat_div,bb74_delay[6],'
            'bb74_delay_mode=2u,bb74_feedback=32u;\n'
            +fragment+
            '\nint main(void){\n'
            'bb430_page=BB430_PAGE_MIXER;bb430_bpm=120u;'
            'bb77_delay_prepare(bb430_bpm);'
            'bb77_delay_begin();'
            'bb77_delay_tap_bus(0u,0LL);'
            'assert(bb78_output_mix(250000LL)==250000LL);'
            'bb430_page=0u;'
            'assert(bb78_output_mix(-123456LL)==-123456LL);'
            'return 0;}\n'
        )
        native(program)

    def test_09d_no_unsupported_64bit_divide_in_repeat_audio(self):
        # The Pi32v2 compiler emitted __divdi3 during bb_fm_render linking.
        # Compile the genuine C fragment to LLVM IR to catch variable 64-bit
        # signed division. A host-native executable alone cannot catch this.
        src=dsp_source(self.source)
        repeat_block=src[src.index('static int64_t bb78_output_mix(int64_t dry)'):]
        self.assertNotIn('bb78_acc/(int64_t)bb78_decim',repeat_block)
        self.assertIn('((int32_t)(bb78_acc>>8u))/(int32_t)bb78_decim',repeat_block)
        self.assertIn('bb78_decim',repeat_block)
        clang=shutil.which('clang')
        if clang is None:
            self.skipTest('clang is not available for 64-bit IR division check')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'repeat_div.c'
            f.write_text('#include <stdint.h>\n'+
                         'static uint8_t bb74_repeat_div,bb74_delay[6],'
                         'bb74_delay_mode=2u,bb74_feedback=32u;\n'+
                         src+'\n'+
                         'int64_t repeat_entry(int64_t v) { bb430_page=BB430_PAGE_MIXER; '
                         'bb430_bpm=120u; return bb78_output_mix(v); }\n')
            ir=subprocess.run([clang,'-std=c11','-O2','-S','-emit-llvm',
                               str(f),'-o','-'],capture_output=True,text=True)
            self.assertEqual(ir.returncode,0,ir.stderr)
            self.assertNotRegex(ir.stdout,r'\bsdiv i64\b')
            self.assertNotRegex(ir.stdout,r'\budiv i64\b')

    def test_09e_decimation_no_overflow_and_pcm_equivalence(self):
        # Worst-case accumulator width and signed rounding difference from
        # the previous (64-bit) formula. C's signed / truncates toward zero.
        def cdiv(n,d):
            return n//d if n>=0 else -((-n)//d)
        def shift(n):return n>>8
        for decim in (8,9,12,16,31,64,127,128,255):
            for sample in (-(2**31), -(2**31)+1, -8388608, -1, 0, 1,
                           8388607, 2**31-1):
                acc=sample*decim
                shifted=shift(acc)
                self.assertGreaterEqual(shifted,-2**31)
                self.assertLessEqual(shifted,2**31-1)
                old=shift(cdiv(acc,decim))
                new=cdiv(shifted,decim)
                self.assertLessEqual(abs(old-new),1,(decim,sample,old,new))
        rng=random.Random(763)
        for decim in (8,16,40,100,255):
            for _ in range(40):
                acc=sum(rng.randint(-(2**31),2**31-1) for _ in range(decim))
                shifted=acc>>8
                self.assertLessEqual(abs(shifted),2**31)
                self.assertLessEqual(abs((cdiv(acc,decim)>>8)-cdiv(shifted,decim)),1)

    def test_10_navigation_hold_guard_native(self):
        src=self.source
        begin=src.index('static void bb53_mixer_keys(uint32_t notes)\n{')
        end=src.index('static void bb53_mixer_controls(void)',begin)
        key_handler=src[begin:end]
        program=r'''#include <stdint.h>
#include <assert.h>
static uint32_t bb53_mixer_prev,bb78_repeat_latched;
static uint8_t bb74_repeat_div,bb65_muted,bb53_mute[5];
static void bb903_mark_full(void){}
'''+key_handler+r'''
int main(void){
    /* Enter mixer with a high synth key already held: no phantom repeat. */
    bb53_mixer_prev=(1u<<21u);
    bb53_mixer_keys(1u<<21u);
    assert(bb74_repeat_div==0u);
    bb53_mixer_keys(0u);
    bb53_mixer_keys(1u<<21u);
    assert(bb74_repeat_div==1u);
    bb53_mixer_keys((1u<<21u)|(1u<<26u));
    assert(bb74_repeat_div==4u);
    bb53_mixer_keys(0u);
    assert(bb74_repeat_div==0u);
    return 0;
}
'''
        native(program)

    def test_10_builder_cli_arguments(self):
        runner=(ROOT/'scripts/build-beta78-beat-repeat-macos.sh').read_text()
        for arg in ('--stock', '"$STOCK"','--reference998','"$REF998"','--reference999','"$REF999"'):
            self.assertIn(arg,runner)
        self.assertIn('build_beta78_beat_repeat.py',runner)

    def test_11_build_pins_all_ancestors(self):
        build=(ROOT/'hardware/ac791n/tools/build_beta78_beat_repeat.py').read_text()
        for key in ('PIN_762','repeat.PARENT_SHA','src763=repeat.patch(src762)','repeat.shadow(src763)','repeat.MARKER','parent.main()'):
            self.assertIn(key,build)

    def test_12_project_sync_not_modified(self):
        self.assertEqual(self.parent.count('#include "bb72_project_sync.c"'),self.source.count('#include "bb72_project_sync.c"'))
        self.assertIn('FX1 delay is suspended',ctl.REPEAT_DSP)

if __name__=='__main__':unittest.main()
