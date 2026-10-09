"""Compiled tests of the actual Beta 4.8 sequencer C helper implementation."""
import pathlib,subprocess,tempfile,unittest,shutil,sys,hashlib,re
ROOT=pathlib.Path(__file__).resolve().parents[1]
PART=ROOT/'hardware/ac791n/tools/beta48/poly_seq.inc'
BUILDER=ROOT/'hardware/ac791n/tools/build_beta48.py'
SCRIPT=ROOT/'scripts/build-hardware-beta48-macos.sh'

HARNESS=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define BB430_SEQ_STEPS 64u
#define BB430_TRACK_FM 3u
#define BB430_EVENT_EMPTY 255u
#define BB440_INFO_MASK 0x0381u
#define BB48_NONE 0xFFu
static uint8_t bb430_seq_event[5][BB430_SEQ_STEPS];
static uint16_t bb440_fm_gate[BB430_SEQ_STEPS];
static uint8_t bb440_seq_grid[5];
static uint8_t bb440_recording_active,bb430_seq_running,bb440_record_track;
static uint8_t bb440_seq_edit_step[5];
static uint32_t bb440_transport_tick;
static uint32_t bb47_poly_prev_notes;
static uint32_t bb47_active_mask;
static void bb47_poly_keys(uint32_t mask) {bb47_poly_prev_notes=mask;bb47_active_mask=mask;}
static uint32_t bb440_grid_ticks(uint32_t unused) {(void)unused;return 24u;}
static void bb431_seq_mark(uint16_t unused) {(void)unused;}
static uint8_t bb48_note2[BB430_SEQ_STEPS],bb48_undo_note2[BB430_SEQ_STEPS];
static uint16_t bb48_gate2[BB430_SEQ_STEPS],bb48_undo_gate2[BB430_SEQ_STEPS];
static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;
static uint8_t bb48_record_active[2],bb48_record_note[2],bb48_record_step[2],bb48_record_slot[2];
static uint32_t bb48_record_begin[2];
'''
TAIL=r'''
static void init(void) {
    uint32_t k;
    for(k=0;k<BB430_SEQ_STEPS;k++){
        bb48_note2[k]=BB48_NONE;bb48_gate2[k]=75;
        bb430_seq_event[BB430_TRACK_FM][k]=BB430_EVENT_EMPTY;
        bb440_fm_gate[k]=75;
    }
    bb440_recording_active=1;bb430_seq_running=1;bb440_record_track=BB430_TRACK_FM;
    bb440_seq_edit_step[BB430_TRACK_FM]=3;
}
int main(void) {
    init();
    bb430_seq_event[BB430_TRACK_FM][3]=4;
    bb48_note2[3]=7;
    bb440_fm_gate[3]=100; /* first note 24 PPQN ticks */
    bb48_gate2[3]=200;    /* second note 48 PPQN ticks */
    bb48_step_play(3,10);
    assert(bb48_seq_mask == ((1u<<4)|(1u<<7)));
    assert(bb47_active_mask==bb48_seq_mask);
    assert(bb48_seq_off_tick[4]==34 && bb48_seq_off_tick[7]==58);
    bb48_tick_noteoffs(33);
    assert(bb48_seq_mask==((1u<<4)|(1u<<7)));
    bb48_tick_noteoffs(34);
    assert(bb48_seq_mask==(1u<<7));
    bb48_tick_noteoffs(58);
    assert(bb48_seq_mask==0);
    /* Fast same-pitch re-trigger refreshes note-on and gate. */
    bb48_step_play(3,60);
    bb48_step_play(3,70);
    assert(bb48_seq_off_tick[4]==94 && bb48_seq_off_tick[7]==118);
    /* Two record slots remain independent. */
    bb440_transport_tick=100;
    bb48_record_press(4);
    bb48_record_press(7);
    assert(bb48_record_active[0] && bb48_record_active[1]);
    bb440_transport_tick=112;
    bb48_record_release(1u<<7);
    assert(!bb48_record_active[0] && bb48_record_active[1]);
    assert(bb440_fm_gate[3]==50);
    bb440_transport_tick=124;
    bb48_record_release(0);
    assert(!bb48_record_active[1] && bb48_gate2[3]==100);
    /* Record stop clears any pending gates and stops voices. */
    bb48_record_press(4);
    bb48_record_cancel();
    assert(!bb48_record_active[0] && !bb48_record_active[1]);
    bb48_seq_reset();
    assert(bb48_seq_mask==0 && bb47_active_mask==0);
    puts("PASS: tick-accurate two-note gates, release, record and reset");
    return 0;
}
'''

class CBehaviorTests(unittest.TestCase):
    def test_actual_poly_sequence_helpers_compile_and_execute(self):
        cc=shutil.which('cc') or shutil.which('gcc')
        if not cc:self.skipTest('No C compiler present; execute on developer machine')
        helper=PART.read_text()
        # The actual embedded file declares globals in its first block; the
        # firmware builder inserts equivalent globals by the sequencer globals.
        helper=helper[helper.index('static __attribute__((noinline,used)) void bb48_drive'):]
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d); src=path/'p.c'; exe=path/'test';src.write_text(HARNESS+helper+TAIL)
            run=subprocess.run([cc,'-std=c11','-O0','-Wall','-Wextra','-Wno-unused-variable',
                                '-Wno-unused-function','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertIn('PASS: tick-accurate',run.stdout)

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=BUILDER.read_text();cls.c=PART.read_text()
    def test_correct_eight_character_product(self):
        self.assertIn("PRODUCT='FM-1_949'",self.s)
        self.assertIn("len(PRODUCT.encode('ascii'))!=8",self.s)
    def test_constructor_chain_keeps_original(self):
        self.assertIn('old_patch=b47.patch_poly_source',self.s)
        self.assertIn('patch_beta48(old_patch(s))',self.s)
        self.assertIn('base.SEED[\'build_app\']()',self.s)
    def test_reuse_4_7_1_voice_slots(self):
        self.assertIn('bb47_poly_keys(',self.c)
        self.assertNotIn('bb_msfa_voice_t',self.c)
    def test_independent_record_and_play(self):
        self.assertIn('bb48_step_play',self.c)
        self.assertIn('bb48_tick_noteoffs',self.c)
        self.assertIn('bb48_record_release',self.c)
        self.assertIn('bb48_record_press',self.c)
    def test_undo_quantise_half_double_participate(self):
        for label in ('two-note undo snapshot','two-note undo restore',
                      'quant scratch playback','half pattern','double pattern'):
            self.assertIn(label,self.s)
    def test_stock_and_link_guards(self):
        for label in ('STOCK_SHA256','validate_beta44_source','validate_bank_source',
                      'validated_voices','BB48_SEQ_MARKER','FM TWO NOTE SEQ 949',
                      'STOP: app tail under 8 KB','preflight.py'):
            self.assertIn(label,self.s+self.c)
    def test_exact_four_command_launcher_exists(self):
        self.assertTrue(SCRIPT.is_file())
        self.assertIn('build_beta48.py',SCRIPT.read_text())
        self.assertIn('FM1_BBoy_Hardware_Beta48.fwsc',SCRIPT.read_text())

if __name__=='__main__':unittest.main()


class BuilderAnchorRegressionTests(unittest.TestCase):
    """Regression for duplicated FM-off call in the sampler/drum SEQ branches."""
    def _transform(self, sample):
        import ast
        from types import SimpleNamespace
        tree=ast.parse(BUILDER.read_text())
        f=next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name=='func_n')
        # Mimic the inherited C brace matcher without requiring the toolchain.
        def braces(text,at):
            depth=0
            for i in range(at,len(text)):
                if text[i]=='{':depth+=1
                elif text[i]=='}':
                    depth-=1
                    if depth==0:return i
            raise ValueError('unbalanced')
        namespace={'base':SimpleNamespace(_find_matching_brace=braces)}
        exec(compile(ast.Module(body=[f],type_ignores=[]),'<builder>', 'exec'),namespace)
        return namespace['func_n'](sample,'static void bb430_seq_keys(uint32_t notes)',
             'bb_sample_from_keys(0u); bb_fm_from_keys(0u);',
             'bb_sample_from_keys(0u); bb48_drive(0u);',
             'sampler and drum SEQ FM poly playback',2)

    @staticmethod
    def example(n):
        body=''.join('if (mode%d) { bb_sample_from_keys(0u); bb_fm_from_keys(0u); }\n'%i for i in range(n))
        return 'static void bb430_seq_keys(uint32_t notes)\n{\n'+body+'}\n'

    def test_both_sampler_and_drum_tails_replaced(self):
        out=self._transform(self.example(2))
        self.assertEqual(out.count('bb48_drive(0u);'),2)
        self.assertNotIn('bb_fm_from_keys(0u);',out)

    def test_rejects_missing_or_new_extra_branch(self):
        for n in (1,3):
            with self.subTest(n=n),self.assertRaises(SystemExit):
                self._transform(self.example(n))

    def test_builder_uses_guarded_two_branch_transform(self):
        s=BUILDER.read_text()
        self.assertIn("'sampler and drum SEQ FM poly playback',2)",s)
        self.assertNotIn("'drum SEQ FM poly playback')",s)


class LegacyValidatorParityRegressionTests(unittest.TestCase):
    """Beta 4.4 safety checking stays active while FM route evolves."""
    def _normalise(self, route):
        import ast
        from types import SimpleNamespace
        tree=ast.parse(BUILDER.read_text())
        node=next(x for x in tree.body if isinstance(x,ast.FunctionDef)
                  and x.name=='beta44_validation_copy')
        def braces(text,at):
            depth=0
            for i in range(at,len(text)):
                if text[i]=='{':depth+=1
                elif text[i]=='}':
                    depth-=1
                    if depth==0:return i
            raise ValueError('unbalanced source')
        ns={'base':SimpleNamespace(_find_matching_brace=braces)}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<builder>', 'exec'),ns)
        return ns['beta44_validation_copy'](route)

    @staticmethod
    def source(route):
        return 'static void bb430_route_keys(uint32_t notes)\n{\n' + route + '\n}\n'

    @staticmethod
    def valid_route():
        return ('    if (bb430_page==BB430_PAGE_HOME) { bb48_drive(0u); return; }\n'
                '    if (bb430_page==BB430_PAGE_SYNTH) {\n'
                '        if (bb430_seq_running) { bb48_drive(notes); }\n'
                '        else { bb47_poly_keys(notes); }\n'
                '        return;\n'
                '    }\n'
                '    if (bb430_page==BB430_PAGE_DRUM) {bb430_drum_keys(notes); return; }\n')

    def test_live_poly_route_is_preserved_in_real_input(self):
        actual=self.source(self.valid_route())
        frozen=self._normalise(actual)
        self.assertEqual(frozen.count('bb_fm_from_keys(notes);'),1)
        self.assertNotIn('bb_fm_from_keys(notes);',actual)
        self.assertEqual(frozen.count('bb47_poly_keys(notes);'),1)
        self.assertEqual(frozen.count('bb48_drive(0u);'),1)

    def test_missing_poly_route_cannot_pass_legacy_gate(self):
        for altered in ('bb48_drive(notes);','bb47_poly_keys(notes);',
                        'bb48_drive(0u);','bb430_drum_keys(notes);',
                        'if (bb430_seq_running)'):
            with self.subTest(marker=altered),self.assertRaises(SystemExit):
                self._normalise(self.source(self.valid_route().replace(altered,'',1)))

    def test_mono_route_or_duplicate_running_route_rejected(self):
        with self.assertRaises(SystemExit):
            self._normalise(self.source(self.valid_route().replace(
                'bb48_drive(notes);','bb_fm_from_keys(notes);')))
        with self.assertRaises(SystemExit):
            self._normalise(self.source(self.valid_route().replace(
                'bb48_drive(notes);','bb48_drive(notes); bb48_drive(notes);')))

    def test_builder_still_invokes_entire_4_4_validator(self):
        code=BUILDER.read_text()
        self.assertIn('base.validate_beta44_source(beta44_validation_copy(frozen))',code)
        self.assertIn("base.DXBANK['validate_bank_source'](src)",code)
        self.assertIn('base.B432_FINAL_DRUM(beta44_validation_copy(src),drums)',code)
        self.assertIn('b47.b46.b45.validate_beta45_source_bank(',code)


class InheritedMaterialiserRegressionTests(unittest.TestCase):
    """Regression for the exact Beta 4.4 retained-payload STOP in 4.7 materialisation.

    Not a superficial string-presence test: execute the extracted builder
    compatibility functions against a *strict* legacy check that rejects the
    real Beta 4.8 routing. It must receive only a normalised validation copy,
    while the compilation source is untouched.
    """
    @staticmethod
    def source():
        return '''
static const char bb_start[] = "BBOY STARTUP 949";
static const char bb_poly[] = "FM TWO NOTE SEQ 949";
static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_HOME) { bb48_drive(0u); return; }
    if (bb430_page==BB430_PAGE_SYNTH) {
        if (bb430_seq_running) { bb48_drive(notes); }
        else { bb47_poly_keys(notes); }
        return;
    }
    if (bb430_page==BB430_PAGE_DRUM) {bb430_drum_keys(notes);return;}
}
static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)
{
    if (track<BB410_TRACKS) bb430_seq_trigger_sampler(track,step,100);
    else if (track==BB430_TRACK_FM) { bb48_step_play(step,abs_tick); }
    else if (track==BB430_TRACK_DR) { bb_sample_trigger(1); }
}
static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)
{
    bb48_tick_noteoffs(tick);
}
'''

    def _invoke(self, src, before='static const char base[]="BBOY STARTUP 946";'):
        import ast
        from types import SimpleNamespace
        builder = BUILDER.read_text()
        tree = ast.parse(builder)
        names = ('beta44_validation_copy', 'beta44_retained_validation_copy',
                 'beta48_guarded_retained')
        functions = [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in names]
        self.assertEqual({f.name for f in functions}, set(names))

        def braces(code, at):
            depth = 0
            for i in range(at, len(code)):
                if code[i] == '{': depth += 1
                elif code[i] == '}':
                    depth -= 1
                    if not depth: return i
            raise AssertionError('Unbalanced C source')

        calls = []
        def strict_b44_validator(raw_before, after, drums):
            # This emulates the *actual* Beta 4.4 retained validator's two
            # poly-incompatible checks. They must remain enabled.
            import re
            route = re.search(r'static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}', after, re.S)
            self.assertIsNotNone(route)
            if 'bb_fm_from_keys(notes);' not in route.group(1):
                raise SystemExit('STOP: Beta 4.4 live route missing: bb_fm_from_keys(notes);')
            disp = re.search(r'static void bb440_dispatch_event\(uint32_t track,uint32_t step,uint32_t abs_tick\)\n\{(.*?)\n\}', after, re.S)
            self.assertIsNotNone(disp)
            if 'bb_fm_note_on' not in disp.group(1):
                raise SystemExit('STOP: Beta 4.4 sequencer destination route missing: bb_fm_note_on')
            calls.append((raw_before, after, drums))

        ns = {'base': SimpleNamespace(_find_matching_brace=braces),
              '_original_beta44_retained': strict_b44_validator}
        exec(compile(ast.Module(body=functions, type_ignores=[]), '<extracted>', 'exec'), ns)
        ns['beta48_guarded_retained'](before, src, ['unchanged drum arrays'])
        return calls

    def test_actual_previously_failing_inherited_check_passes_without_rewriting_source(self):
        source = self.source()
        self.assertIn('bb48_drive(notes);', source)
        self.assertIn('bb48_step_play(step,abs_tick);', source)
        calls = self._invoke(source)
        self.assertEqual(len(calls), 1)
        self.assertIn('bb_fm_from_keys(notes);', calls[0][1])
        self.assertIn('bb_fm_note_on((uint32_t)ev);', calls[0][1])
        self.assertIn('bb48_drive(notes);', source)
        self.assertNotIn('bb_fm_note_on((uint32_t)ev);', source)

    def test_unsafe_poly_mutations_cannot_pass_inherited_gate(self):
        source = self.source()
        mutations = (
            ('bb48_drive(notes);', 'bb_fm_from_keys(notes);'),
            ('bb48_drive(notes);', ''),
            ('bb48_step_play(step,abs_tick);', ''),
            ('bb48_step_play(step,abs_tick);', 'bb_fm_note_on(3);'),
            ('bb48_tick_noteoffs(tick);', ''),
            ('bb47_poly_keys(notes);', ''),
        )
        for old, new in mutations:
            with self.subTest(old=old, new=new), self.assertRaises(SystemExit):
                self._invoke(source.replace(old, new, 1))

    def test_inherited_47_materialiser_uses_shared_validator_symbol(self):
        source = BUILDER.read_text()
        self.assertIn('base.validate_beta44_retained_payloads = beta48_guarded_retained', source)
        self.assertIn('_original_beta44_retained(before, validation_only, drums)', source)
        self.assertIn('_original_beta44_retained(before, after, drums)', source)
        self.assertIn('bb48_step_play(step,abs_tick);', source)



class Beta432FinalValidatorRegressionTests(unittest.TestCase):
    """Exercise the exact *final FM/drum route* failure that survived FIX3.

    The real Beta 4.3.2 module is present on the user's Mac. Extract its
    genuine validator and run it on a synthetic source that satisfies every
    other retained drum gate, then verify the compatibility copy, rejection
    of a removed FM route and preservation of drum safety checks.
    """
    @staticmethod
    def _compat(source):
        import ast
        from types import SimpleNamespace
        tree=ast.parse(BUILDER.read_text())
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                  and n.name=='beta44_validation_copy')
        def braces(text,at):
            depth=0
            for i in range(at,len(text)):
                if text[i]=='{':depth+=1
                if text[i]=='}':
                    depth-=1
                    if depth==0:return i
            raise ValueError('C braces unmatched')
        scope={'base':SimpleNamespace(_find_matching_brace=braces)}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<compat>', 'exec'),scope)
        return scope['beta44_validation_copy'](source)

    @staticmethod
    def _fixture():
        required = (
            '#define BB_SAMPLE_FIRST_KEY 19u',
            '#define BB_SAMPLE_PAD_COUNT 8u',
            '#define BB_SAMPLE_KEY_MASK (0xFFu << BB_SAMPLE_FIRST_KEY)',
            '#define BB_SAMPLE_TUNE_ENCODER 2u',
            'BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]',
            'BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT]',
            'bb_sample_voice[BB_SAMPLE_PAD_COUNT]',
            'bb_sample_tune_steps',
            'v->phase_q16 += v->step_q16',
            '(s1 - s0)',
            'bb_sample_mix_one(s);',
            '"DRUM BANK 8"',
            '"8 SAMPLE VOICES"',
            '"K1 SAMPLE TUNE"',
            '"LINEAR INTERPOLATION"',
            '"C5-G5 DRUM PADS"',
            '"TOP KEY ONE SHOT"',
        )
        route='''static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_HOME) { bb48_drive(0u); return; }
    if (bb430_page==BB430_PAGE_SYNTH) {
        if (bb430_seq_running) { bb48_drive(notes); }
        else { bb47_poly_keys(notes); }
        return;
    }
    if (bb430_page==BB430_PAGE_DRUM) { bb430_drum_keys(notes); return; }
    bb40_edit_mode=1u;
    bb40_chop_keys(notes&BB_CHOP_KEY_MASK);
}
'''
        return '\n'.join(required)+'\n'+route

    @staticmethod
    def _legacy_function():
        import ast
        import re
        # Real source on Mac, where the firmware toolchain lives.
        upstream=ROOT/'hardware/ac791n/tools/build_beta432.py'
        if not upstream.is_file(): return None
        tree=ast.parse(upstream.read_text())
        func=next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                  and n.name=='validate_beta43_final_drum_source')
        ns={'re':re,'DRUM':None}
        exec(compile(ast.Module(body=[func],type_ignores=[]),str(upstream),'exec'),ns)
        return ns['validate_beta43_final_drum_source']

    def test_exact_upstream_validator_reports_original_failure_then_accepts_compat_copy(self):
        f=self._legacy_function()
        if f is None:
            self.skipTest('full Beta 4.3.2 upstream validator available on Mac build repo')
        src=self._fixture()
        with self.assertRaisesRegex(SystemExit,'Beta 4.3.2 final FM/drum route missing'):
            f(src,[])
        f(self._compat(src),[])
        # A missing real poly route may not be converted into a passing copy.
        with self.assertRaises(SystemExit):
            f(self._compat(src.replace('bb48_drive(notes);','')),[])
        # The original drum checker must still fail if a drum-engine invariant is lost.
        with self.assertRaisesRegex(SystemExit,'retained drum-engine gates missing'):
            f(self._compat(src.replace('"DRUM BANK 8"','')),[])

    def test_final_drum_gate_is_called_with_checked_copy_not_actual_source(self):
        src=BUILDER.read_text()
        self.assertIn('base.B432_FINAL_DRUM(beta44_validation_copy(src),drums)',src)
        self.assertNotIn('base.B432_FINAL_DRUM(src,drums)',src)
        unmodified=self._fixture()
        adapted=self._compat(unmodified)
        self.assertIn('bb48_drive(notes);',unmodified)
        self.assertNotIn('bb_fm_from_keys(notes);',unmodified)
        self.assertIn('bb_fm_from_keys(notes);',adapted)
        self.assertIn('bb430_drum_keys(notes);',adapted)

    def test_readme_version_and_four_commands_stay_consistent(self):
        readme=(ROOT/'README_INSTALL.txt').read_text()
        self.assertIn('FM1_BBoy_Beta48_Source_Patch_FIX4.zip',readme)
        self.assertIn("test_beta48_*.py",readme)
        self.assertIn('build-hardware-beta48-macos.sh',readme)


class OptimisedSymbolRetentionTests(unittest.TestCase):
    """Regression for the actual missing bb48_step_play ELF symbol on Mac."""
    REQUIRED=('bb48_step_play','bb48_tick_noteoffs','bb48_record_press','bb48_drive')

    def test_poly_helpers_survive_optimised_dead_code_elimination(self):
        cc=shutil.which('cc') or shutil.which('gcc')
        nm=shutil.which('nm')
        if not cc or not nm:self.skipTest('Native C compiler and nm unavailable')
        source=PART.read_text()
        source=source[source.index('static __attribute__((noinline,used)) void bb48_drive'):]
        with tempfile.TemporaryDirectory() as d:
            tmp=pathlib.Path(d);src=tmp/'poly.c';exe=tmp/'polytest'
            src.write_text(HARNESS+source+TAIL)
            args=[cc,'-std=c11','-Os','-ffunction-sections','-fdata-sections',
                  '-Wall','-Wextra','-Wno-unused-variable','-Wno-unused-function','-Werror',
                  str(src),('-Wl,-dead_strip' if sys.platform=='darwin' else '-Wl,--gc-sections'),'-o',str(exe)]
            run=subprocess.run(args,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            syms=subprocess.run([nm,str(exe)],capture_output=True,text=True)
            self.assertEqual(syms.returncode,0,syms.stderr)
            for name in self.REQUIRED:
                with self.subTest(name=name):
                    self.assertRegex(syms.stdout, r'(?m)^[0-9a-fA-F]+ [tT] _?'+re.escape(name)+r'$')

    def test_builder_checks_optimised_functions_in_object(self):
        code=BUILDER.read_text();helper=PART.read_text()
        self.assertIn("for name in expected_poly_symbols:",code)
        self.assertIn("symbols=base.base.tc('common/bin/objdump'",code)
        self.assertIn("fn=helpers.index('static __attribute__((noinline,used)) void bb48_drive')",code)
        for n in self.REQUIRED:
            self.assertEqual(helper.count('static __attribute__((noinline,used)) void '+n+'('),1)
            self.assertIn("'"+n+"'",code)

    def test_helper_bodies_not_changed_from_fix4(self):
        # Actual full-file content comparison after reversing only the four
        # attribute additions. Guards against accidental DSP/timing changes.
        source=PART.read_text()
        for n in self.REQUIRED:
            source=source.replace('static __attribute__((noinline,used)) void '+n+'(',
                                  'static void '+n+'(')
        self.assertEqual(hashlib.sha256(source.encode()).hexdigest(),
                         'b463d414a270fb6eaa7fa943d538be54db23f5ebc2b8a3a0556c10276cff8f43')
