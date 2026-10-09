"""Desktop performance contracts plus compiled C behavior for Beta 4.9."""
import pathlib, tempfile, subprocess, shutil, unittest, ast, types, re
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
    def test_factory_screen_anchor_matches_inherited_beta46(self):
        """Regression: original PATCH A declaration is gone since Beta 4.6."""
        tree=ast.parse(PY)
        once_node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='once')
        func_node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='func')
        patch_node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_beta49')
        call=next(n.value for n in patch_node.body
                  if isinstance(n,ast.Assign) and isinstance(n.value,ast.Call)
                  and isinstance(n.value.func,ast.Name) and n.value.func.id=='func'
                  and n.value.args and n.value.args[-1].value=='desktop-like performance screen')
        signature, before, after, why=[ast.literal_eval(a) for a in call.args[1:]]
        self.assertIn('const char *p=bb46_factory_index',before)
        self.assertNotIn('char p[8]="PATCH A"',before)
        def brace_close(src,openpos):
            depth=0
            for i in range(openpos,len(src)):
                if src[i]=='{':depth+=1
                if src[i]=='}':
                    depth-=1
                    if depth==0:return i
            raise AssertionError('unterminated C function')
        namespace={'base':types.SimpleNamespace(_find_matching_brace=brace_close)}
        module=ast.fix_missing_locations(ast.Module(body=[once_node,func_node],type_ignores=[]))
        exec(compile(module,'isolated_patch.py','exec'),namespace)
        factory='''static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    const char *p=bb46_factory_index < BB46_FACTORY_COUNT ?
        BB46_FACTORY_NAMES[bb46_factory_index] : "ENGINEERING";
    bb903_text(px,sy,8,108,"PRESETS = 8 FACTORY PATCHES",BB_GREEN,1);
    bb903_text(px,sy,8,86,"2-VOICE RETRIGGER 4.7.1",BB_WHITE,1);
}'''
        patched=namespace['func'](factory,signature,before,after,why)
        self.assertEqual(patched.count('bb49_render_perf(px,sy);'),1)
        self.assertEqual(patched.count('const char *p=bb46_factory_index'),1)
        self.assertIn('PRESETS = 8 FACTORY PATCHES',patched)
        self.assertLess(patched.index('bb49_render_perf(px,sy)'),patched.index('const char *p='))
        # If the inherited factory screen changes, fail closed.
        with self.assertRaises(SystemExit):
            namespace['func'](factory.replace('bb46_factory_index','bb46_unknown_index'),
                              signature,before,after,why)

    def test_print_helper_declarations_precede_all_bet44_callers(self):
        # Regression for Mac pi32v2 clang: implicit declarations become fatal
        # static-vs-nonstatic conflicts at the later performance.inc definitions.
        tree=ast.parse(PY)
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_beta49')
        assignments=[n for n in patch.body if isinstance(n,ast.Assign)
                     and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
                     and n.targets[0].id=='forward']
        self.assertEqual(len(assignments),1)
        forward=ast.literal_eval(assignments[0].value)
        expected={
            'bb49_print_clear':'void',
            'bb49_print_capture_undo':'void',
            'bb49_print_restore_undo':'void',
            'bb49_print_step_clear':'uint32_t step',
            'bb49_print_resize':'uint32_t old_period,uint32_t new_period,uint32_t doubling',
        }
        for name,args in expected.items():
            if args=='void':args='void'
            self.assertIn(f'static void {name}({args});',forward)
            self.assertRegex(C,rf'static void {name}\s*\({re.escape(args)}\)')
        first_decl=PY.index("src=once(src,'static void bb440_clear_track(uint32_t track)'")
        first_usage=PY.index("src=func(src,'static void bb440_clear_track(uint32_t track)'")
        self.assertLess(first_decl,first_usage)

        # Compile with the exact generated order: early Beta44 SEQ callers,
        # THEN the inserted performance.inc definitions. The original FIX1
        # fails this same test with 3 implicit/nonstatic declaration conflicts.
        early=r'''
static void bb440_clear_track(uint32_t track){if(track==BB430_TRACK_FM)bb49_print_clear();}
static void bb440_capture_undo(uint32_t t){if(t==BB430_TRACK_FM)bb49_print_capture_undo();}
static void bb440_undo(uint32_t t){if(t==BB430_TRACK_FM)bb49_print_restore_undo();}
static void bb431_seq_clear_current(uint32_t s){bb49_print_step_clear(s);}
static void bb440_half_double(uint32_t a){bb49_print_resize(24u,48u,a);}
'''
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('C compiler not present')
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);src=d/'test.c';exe=d/'test'
            src.write_text(STUB+'\n'+forward+early+C+'\n'+TAIL)
            cp=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra',
                               '-Wno-unused-function','-Wno-unused-variable',
                               '-Wno-unused-parameter','-Werror=implicit-function-declaration',
                               '-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)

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
    def test_linked_app_identity_has_two_expected_distinct_contexts(self):
        """Regression: proven Beta 4.8 has TWO linked ID string sites, not one."""
        tree=ast.parse(PY)
        validate=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                      and n.name=='validate_beta49_linked_identity')
        ns={}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[validate],type_ignores=[])),
                     'identity_only.py','exec'),ns)
        check=ns['validate_beta49_linked_identity']
        one=b'BETA 4.3.2 FM-1_951\x00'
        two=b'IDENTITY FM-1_951\x00'
        check(b'prefix'+one+b'middle'+two+b'suffix')
        for bad in (one, two, one+one+two, one+two+two,
                    one+two+b'unexpected FM-1_951',
                    b'BETA 4.3.2 FM-1_949\x00'+two,
                    b'BETA 4.3.2 FM-1_950\x00'+two):
            with self.subTest(bad=bad),self.assertRaises(SystemExit):check(bad)
        # The C source + firmware-package ID remain new, never normalize back.
        self.assertIn("PRODUCT='FM-1_951'",PY)
        self.assertIn('validate_beta49_linked_identity(app)',PY)
        self.assertIn("src=src.replace('FM-1_949','FM-1_951')",PY)

    def test_fix5_rejects_old_firmware_identity_and_preserves_feature_code(self):
        self.assertIn("PRODUCT='FM-1_951'",PY)
        self.assertIn("b'FM-1_950',b'usb_update_mode'",PY)
        self.assertIn('bb49_chord_record_route(notes,1u)',PY)
        self.assertIn('bb49_chord_record_route(notes,0u)',PY)
        self.assertIn('FM PERFORMANCE CHORD ARP 951',C)
        self.assertIn("'FM-1_949','FM-1_951'",PY)
        self.assertNotIn("'FM-1_949','FM-1_950'",PY)

    def test_identity_guard_preserves_other_linked_image_checks(self):
        self.assertIn("app.count(marker)!=1",PY)
        self.assertIn('base.base.patch_stock_fwsc(raw,app,PRODUCT)',PY)
        self.assertIn('MIN_FREE_APP=8192',PY)
        self.assertIn('preflight.py',PY)
        # The main linked loop must not accidentally duplicate the bare 951 guard.
        self.assertNotIn("for marker in (b'FM-1_951'",PY)

    def test_eight_char_uploader_identity(self):self.assertIn("PRODUCT='FM-1_951'",PY)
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
        self.assertIn('FM PERFORMANCE CHORD ARP 951',C)
        self.assertNotIn('bb_msfa_voice_init',C)
        self.assertIn('bb48_drive',C)

if __name__=='__main__':unittest.main()

class Beta49ChordRecordingFix4Tests(unittest.TestCase):
    """CHORD mode must print both generated notes, not just the physical root."""

    @staticmethod
    def chord_helper():
        tree=ast.parse(PY)
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_beta49')
        ass=next(n for n in patch.body if isinstance(n,ast.Assign) and
                 len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and
                 n.targets[0].id=='chord_rec')
        return ast.literal_eval(ass.value)

    def test_native_chord_recording_matches_audible_notes_and_gate_lengths(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('No native C compiler available')
        helper=self.chord_helper()
        mock=r'''
#define BB440_REC_WAIT 3u
static uint8_t bb430_seq_track=BB430_TRACK_FM,bb440_rec_mode=0u;
static uint32_t recorded[16],recorded_count,record_active_mask;
static void bb440_handle_key_event(uint32_t note){
    if(recorded_count<16u)recorded[recorded_count++]=note;
    if(bb440_rec_mode==BB440_REC_WAIT&&!bb430_seq_running){
        bb430_seq_running=1u;bb440_recording_active=1u;
        bb440_record_track=BB430_TRACK_FM;
    }
}
static void bb48_record_press(uint32_t pitch){record_active_mask|=1u<<pitch;}
static void bb48_record_release(uint32_t pitchmask){record_active_mask&=pitchmask;}
static void bb48_drive(uint32_t physical){
    bb48_held_physical=physical;
    bb47_poly_keys(bb49_perf_map(physical)|bb48_seq_mask);
}
'''
        main=r'''
int main(void){
    uint32_t notes;
    bb440_seq_length[BB430_TRACK_FM]=64u;
    bb49_mode=2u;bb49_chord=1u; /* MAJOR */
    bb49_perf_reset();
    bb430_seq_running=1u;bb440_recording_active=1u;
    bb440_record_track=BB430_TRACK_FM;
    notes=1u<<5;
    bb48_drive(notes);
    assert(stub_last_mask==((1u<<5)|(1u<<9)));
    bb49_chord_record_route(notes,1u);
    assert(recorded_count==2u && recorded[0]==5u && recorded[1]==9u);
    assert(record_active_mask==stub_last_mask);
    bb49_chord_record_route(notes,1u);
    assert(recorded_count==2u);
    bb49_chord_record_route(0u,1u);
    assert(record_active_mask==0u);
    /* SYNTH can record, but idle SYNTH must not enter step edit. */
    bb49_perf_reset();recorded_count=0u;bb430_seq_running=0u;
    bb440_recording_active=0u;bb440_rec_mode=0u;
    bb49_chord_record_route(1u<<7,0u);
    assert(recorded_count==0u);
    bb49_chord_record_route(0u,0u);
    bb430_seq_running=1u;bb440_recording_active=1u;
    bb49_chord_record_route(1u<<7,0u);
    assert(recorded_count==2u && recorded[0]==7u && recorded[1]==11u);
    /* Step entry records both tones with stopped transport. */
    bb49_perf_reset();recorded_count=0u;bb430_seq_running=0u;
    bb440_recording_active=0u;bb440_rec_mode=0u;
    bb49_chord_record_route(1u<<3,1u);
    assert(recorded_count==2u && recorded[0]==3u && recorded[1]==7u);
    /* WAIT starts on first note and inserts both. */
    bb49_perf_reset();recorded_count=0u;bb430_seq_running=0u;
    bb440_recording_active=0u;bb440_rec_mode=BB440_REC_WAIT;
    bb49_chord_record_route(1u<<3,0u);
    assert(recorded_count==2u && bb430_seq_running && bb440_recording_active);
    /* ARP is never touched by the new CHORD recorder. */
    bb49_mode=3u;bb49_perf_reset();recorded_count=0u;
    bb49_chord_record_route(1u<<3,0u);
    assert(recorded_count==0u);
    puts("PASS: generated CHORD pairs, releases, SEQ/SYNTH, STEP and WAIT recording");
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            d=pathlib.Path(tmp);c=d/'test.c';exe=d/'test'
            c.write_text(STUB+'\n'+C+'\n'+mock+'\n'+helper+'\n'+main)
            build=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',
                '-Wno-unused-function','-Wno-unused-variable','-Wno-unused-parameter',
                str(c),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertIn('PASS: generated CHORD pairs',run.stdout)

    def test_chord_recorder_routed_from_both_pages_and_arp_unchanged(self):
        h=self.chord_helper()
        self.assertIn('mapped=bb49_two_lowest(bb49_chord_pool(physical));',h)
        self.assertIn('bb48_record_release(mapped);',h)
        self.assertIn('bb49_chord_rec_prev=0u;',C)
        self.assertIn('if(bb49_mode==2u) bb49_chord_record_route(notes,1u);',PY)
        self.assertIn('if(bb49_mode==2u)bb49_chord_record_route(notes,0u);',PY)
        self.assertIn('bb49_print_note(tick,key,rate);live_owner=1u;',C)

    def test_new_source_anchors_patch_exact_beta48_and_beta49_route_shapes(self):
        tree=ast.parse(PY)
        fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_beta49')
        change_calls=[]
        for stmt in fun.body:
            if isinstance(stmt,ast.Assign) and isinstance(stmt.value,ast.Call) and \
                isinstance(stmt.value.func,ast.Name) and stmt.value.func.id=='func':
                call=stmt.value
                if len(call.args)>=5:
                    try: why=ast.literal_eval(call.args[-1])
                    except ValueError:continue
                    if why in ('FM SEQ CHORD records expanded generated notes',
                               'FM chord recording on SYNTH performance page'):
                        change_calls.append((why,)+tuple(ast.literal_eval(a) for a in call.args[1:]))
        self.assertEqual(len(change_calls),2)
        for why,signature,old,new,label in change_calls:
            self.assertEqual(why,label)
            self.assertEqual(old.count('bb49_chord_record_route('),0)
            self.assertEqual(new.count('bb49_chord_record_route('),1)
            # The splice must occur in the precise inherited C function, not
            # just leave a comment or unlinked helper in the generated app.
            sample=signature+'\n{\n'+old+'\n}'
            self.assertEqual(sample.count(old),1)
            self.assertEqual(sample.replace(old,new).count('bb49_chord_record_route('),1)
