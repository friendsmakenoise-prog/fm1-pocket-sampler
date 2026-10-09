"""Desktop performance contracts plus compiled C behavior for Beta 4.9."""
import pathlib, tempfile, subprocess, shutil, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
C=(ROOT/'hardware/ac791n/tools/beta49/performance.inc').read_text()
PY=(ROOT/'hardware/ac791n/tools/build_beta49.py').read_text()
BASH=(ROOT/'scripts/build-hardware-beta49-macos.sh').read_text()

STUB=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define BB430_SEQ_STEPS 64u
#define BB430_TRACK_FM 3u
#define BB430_PAGE_SYNTH 2u
#define BB40_ENC_PRESETS 1
#define BB40_ENC_K1 3
#define BB40_ENC_K2 4
#define BB40_ENC_K3 5
#define BB40_ENC_K4 6
#define FM1_NENC 8
#define BB40_PINK 1
#define BB_DIM 2
#define BB_WHITE 3
#define BB_GREEN 4
#define BB_CYAN 5
static struct {int32_t enc_steps[FM1_NENC];} fm1_in;
static uint8_t bb430_seq_running,bb440_recording_active,bb440_record_track,bb440_seq_mute[5],bb440_seq_grid[5];
static uint8_t bb430_bpm;
static uint8_t bb440_seq_length[5];
static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;
static uint32_t stub_last_mask,stub_voices_called;
static void bb47_poly_keys(uint32_t m){stub_last_mask=m;stub_voices_called++;}
static uint32_t bb440_track_period(uint32_t t){return (uint32_t)bb440_seq_length[t]*24u;}
static uint32_t bb440_step_tick(uint32_t t,uint32_t s){(void)t;return s*24u;}
static uint32_t bb440_grid_ticks(uint32_t ignored){(void)ignored;return 24u;}
static uint32_t bb440_ppqn_period_ticks(void){return 100u;}
static void bb48_drive(uint32_t notes);
static void bb430_mark_page(void){}
static void bb40_num3(char *s,uint32_t n){(void)s;(void)n;}
static void bb903_rect(uint16_t *a,uint32_t b,uint32_t c,uint32_t d,uint32_t e,uint32_t f,uint16_t g){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g;}
static void bb903_text(uint16_t *a,uint32_t b,uint32_t c,uint32_t d,const char *e,uint16_t f,uint32_t g){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;(void)g;}
'''
TAIL=r'''
static void bb48_drive(uint32_t notes){bb48_held_physical=notes&0x07FFFFFFu;bb47_poly_keys(bb49_perf_map(bb48_held_physical)|bb48_seq_mask);}
int main(void){
 bb440_seq_length[BB430_TRACK_FM]=64u;
 /* POLY forwards all held notes; proven 4.8 allocator protects two held voices. */
 assert(bb49_mode==0u);
 assert(bb49_perf_map((1u<<9)|(1u<<4)|(1u<<2))==((1u<<9)|(1u<<4)|(1u<<2)));
 bb49_mode=1u;bb49_perf_reset();
 bb49_perf_map((1u<<2));
 assert(bb49_perf_map((1u<<2)|(1u<<6))==(1u<<6));
 assert(bb49_perf_map(1u<<2)==(1u<<2));
 /* MAJOR chord: expanded root+3rd+5th but only the first two sound. */
 bb49_mode=2u;bb49_chord=1u;bb49_perf_reset();
 assert(bb49_perf_map(1u<<5)==((1u<<5)|(1u<<9)));
 /* Full MAJOR shape survives for ARP cycle, despite two-voice chord cap. */
 assert(bb49_chord_pool(1u<<5)==((1u<<5)|(1u<<9)|(1u<<12)));
 bb49_capture_chord((1u<<3)|(1u<<10));
 assert(bb49_chord==9u&&bb49_user_count==2u&&bb49_user_intervals[1]==7);
 assert(bb49_chord_pool(1u<<4)==((1u<<4)|(1u<<11)));
 /* UP / DOWN / UPDN / RND output from desktop's ordered pool. */
 bb49_chord=1u;bb49_pattern=0u;bb49_arp_index=0u;
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==5u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==9u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==12u);
 bb49_pattern=1u;bb49_arp_index=0u;
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==12u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==9u);
 bb49_pattern=2u;bb49_arp_index=0u;bb49_arp_dir=1u;
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==5u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==9u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==12u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==9u);
 assert(bb49_pick_arp(bb49_chord_pool(1u<<5))==5u);
 /* Print at raw 96-PPQN ticks, deduplicate exact tick, preserve gate. */
 bb49_mode=3u;bb49_pattern=0u;bb49_rate=2u;bb49_gate=75u;bb49_perf_reset();
 bb430_seq_running=1u;bb440_recording_active=1u;bb440_record_track=BB430_TRACK_FM;
 bb48_drive(1u<<5);bb49_process_tick(0u);
 assert(bb49_print_count==1u&&bb49_print[0].tick==0u&&bb49_print[0].key==5u&&bb49_print[0].gate==9u);
 bb49_process_tick(1u);bb49_process_tick(12u);
 assert(bb49_print_count==2u&&bb49_print[1].tick==12u);
 /* Printed playback occurs after recording stops even with keys released. */
 bb440_recording_active=0u;bb48_drive(0u);bb48_seq_mask=0u;
 bb49_process_tick(64u*24u);
 assert(bb48_seq_mask&(1u<<5));
 /* Rec clear, undo and half/double manipulate raw tick lane. */
 bb49_print_capture_undo();bb49_print_clear();assert(bb49_print_count==0u);
 bb49_print_restore_undo();assert(bb49_print_count==2u);
 bb49_print_resize(64u*24u,128u*24u,1u);assert(bb49_print_count==4u);
 bb49_print_resize(128u*24u,64u*24u,0u);assert(bb49_print_count==2u);
 bb49_print_step_clear(0u);assert(bb49_print_count==0u);
 /* Performance panel control: 4 modes, ten chords, rate, gate, pattern. */
 bb49_mode=0u;bb49_gate=75u;
 fm1_in.enc_steps[BB40_ENC_K1]=3;fm1_in.enc_steps[BB40_ENC_K2]=2;
 fm1_in.enc_steps[BB40_ENC_K3]=1;fm1_in.enc_steps[BB40_ENC_K4]=1;
 fm1_in.enc_steps[BB40_ENC_PRESETS]=3;
 bb49_perf_controls();
 assert(bb49_mode==3u&&bb49_chord==3u&&bb49_rate==3u&&bb49_gate==80u&&bb49_pattern==3u);
 puts("PASS: desktop mode/chord/ARP/print/undo/control behaviour");
 return 0;
}
'''

class Beta49PerformanceTests(unittest.TestCase):
    def test_native_compiled_performance_engine(self):
        cc=shutil.which('gcc') or shutil.which('clang')
        if not cc:self.skipTest('C compiler not present')
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);src=d/'test.c';exe=d/'test'
            src.write_text(STUB+'\n'+C+'\n'+TAIL)
            cp=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Wno-unused-function','-Wno-unused-variable','-Wno-unused-parameter','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertIn('PASS: desktop mode',run.stdout)
    def test_eight_char_uploader_identity(self):self.assertIn("PRODUCT='FM-1_950'",PY)
    def test_compiled_and_stock_package_safety_checks(self):
        for token in ('STOCK_SHA256','patch_stock_fwsc','validate_beta44_source','B432_FINAL_DRUM','validated_voices','preflight.py','MIN_FREE_APP','MIN_FREE_APP=8192','promote_linked_guard'):
            self.assertIn(token,PY)
    def test_legacy_compatibility_does_not_rewrite_real_source(self):
        self.assertIn('validate_before_legacy(after)',PY)
        self.assertIn('base.SEED[\'build_app\']()',PY)
        self.assertIn("b47.patch_poly_source=lambda src:patch_beta49(_old_patch(src))",PY)
    def test_voice_cap_and_desktop_definitions(self):
        for token in ('bb49_two_lowest','"MONO","CHORD","ARP"','"MAJOR","MINOR","7"','"UP","DOWN","UPDN","RND"','"1/8","1/16","1/32","1/8T","1/16T"','bb49_capture_chord','BB49_PRINT_MAX 256u'):
            self.assertIn(token,C)
    def test_stop_reset_and_undo_and_ui(self):
        for token in ('bb49_perf_reset();','bb49_print_capture_undo();','bb49_print_restore_undo();','bb49_print_resize(','bb49_perf_controls();','bb49_render_perf(px,sy);'):
            self.assertIn(token,PY)
    def test_four_step_installer_contract(self):
        self.assertIn('build_beta49.py',BASH)
        self.assertIn('FM1_BBoy_Hardware_Beta49.fwsc',BASH)
    def test_beta48_inherited_single_running_route_still_matches(self):
        # Beta48's compatibility validator requires one bb48_drive(notes)
        # within the actual SYNTH route. The stopped helper must use its
        # wrapper, or the inherited safeguard would produce another STOP.
        self.assertIn('else bb49_stopped_play(notes);',PY)
        self.assertIn('bb49_stopped_play(uint32_t physical){bb48_drive(physical);}',C)
        self.assertIn("'            if(bb49_mode==0u) bb47_poly_keys(notes);",PY)
        self.assertIn('base.B432_FINAL_DRUM(b48.beta44_validation_copy(checked),drums)',PY)
    def test_print_arp_uses_existing_fm_voice_allocation_not_new_voice(self):
        self.assertIn('bb48_seq_mask|=1u<<key;',C)
        self.assertIn('bb48_seq_off_tick[key]=tick+',C)
        self.assertNotIn('bb_msfa_voice_t',C)
    def test_marker_present_and_no_inherited_fm_synth_changes(self):
        self.assertIn('FM PERFORMANCE CHORD ARP 950',C)
        self.assertNotIn('bb_msfa_voice_init',C)
        self.assertIn('bb48_drive',C)

if __name__=='__main__':unittest.main()
