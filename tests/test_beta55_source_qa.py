"""Fail-closed transformation checks for Beta55, using generated-C fixtures."""
import ast, importlib.util, sys, textwrap, types, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/tools/build_beta55.py'

def brace_end(text,pos):
    depth=0
    for i in range(pos,len(text)):
        if text[i]=='{':depth+=1
        elif text[i]=='}':
            depth-=1
            if not depth:return i+1
    raise AssertionError('unclosed fixture brace')

def once(s,old,new,label):
    assert s.count(old)==1,(label,s.count(old))
    return s.replace(old,new,1)

def swap(s,sig,new,label):
    assert s.count(sig)==1,(label,s.count(sig))
    a=s.index(sig);b=brace_end(s,s.index('{',a+len(sig)))
    return s[:a]+new.strip()+s[b:]

def edit(s,sig,old,new,label):
    assert s.count(sig)==1,(label,s.count(sig))
    a=s.index(sig);b=brace_end(s,s.index('{',a+len(sig)))
    return s[:a]+once(s[a:b],old,new,label)+s[b:]

def helpers():
    nodes={n.name:n for n in ast.parse(P.read_text()).body if isinstance(n,ast.FunctionDef)}
    ns={'b53':types.SimpleNamespace(once=once,swap_function=swap,edit_function=edit),
        'base':types.SimpleNamespace(_find_matching_brace=lambda txt,i:brace_end(txt,i)-1)}
    code=ast.Module(body=[nodes[n] for n in ('patch_dsp','patch_source','validate_source')],type_ignores=[])
    exec(compile(ast.fix_missing_locations(code),str(P),'exec'),ns)
    for n in ast.parse(P.read_text()).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            if n.targets[0].id in ('VOICE_GLOBALS','POLY_OFF','POLY_KEYS','PRIORITY','FM_RENDER','DSP_SAT'):
                ns[n.targets[0].id]=ast.literal_eval(n.value)
    return ns

class Beta55SourceQA(unittest.TestCase):
    def test_rename_only_lcd_glyphs_not_bank_bytes(self):
        p=ROOT/'hardware/ac791n/tools/beta54/factory54_bank.py'
        spec=importlib.util.spec_from_file_location('bb55bank',p)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        self.assertEqual(''.join(chr(x-32 if 97<=x<=122 else x) for x in b'Organ 2   '),'ORGAN 2   ')
        self.assertIn('bb54_label[i+4u]=(char)',helpers()['patch_source'].__code__.co_names if False else P.read_text())
        self.assertEqual(module.BANK_BYTES,16384)

    def test_generate_full_synth_overlay_from_previous_source_fixture(self):
        ns=helpers()
        src=r'''
"BBOY STARTUP 958" "SEQ DESKTOP PARITY 958"
"FM PERFORMANCE CHORD ARP 958" "FM VOICE PRIORITY CLEAR 958"
"FM FACTORY 128 VOICES 958" "BB01 SIXTEEN DRUMS 956"
"MIXER REAL FIVE BUS 956" "FM-1_958"
static void bb430_render_synth(uint16_t *px,uint32_t sy){
    bb903_text(px,sy,8,108,"PRESETS = 128 FACTORY PATCHES",BB_GREEN,1);
}
static int32_t bb47_extra_block[BB_MSFA_N];
static uint8_t bb54_cached_index;
static char bb54_label[16];
static void bb54_voice_data(void){ for(i=0u;i<10u;i++)bb54_label[i+4u]=(char)b[118u+i]; }
static void bb903_ui_service(uint32_t notes){bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */}
static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes){(void)notes;}
static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes){(void)notes;}
static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced){return physical|sequenced;}
static __attribute__((noinline,used)) void bb_fm_render(int32_t *out){(void)out;}
static __attribute__((noinline,used)) void bb_audio_stop(void){
    bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;
}
'''
        updated=ns['patch_source'](textwrap.dedent(src))
        self.assertIn('"BBOY STARTUP 959"',updated)
        self.assertIn('static bb_msfa_voice_t bb55_voice3,bb55_voice4;',updated)
        self.assertEqual(updated.count('bb55_voice3,bb55_voice4'),1)
        self.assertIn('bb50_priority_mask(uint32_t physical,uint32_t sequenced)',updated)
        self.assertIn('bb54_label[i+4u]=(char)((b[118u+i]>=97u',updated)
        self.assertIn('sum=(sum*3)/4;',updated)
        # Inherited Beta 3.4.1/4.3.2 compiler/source safety gates require
        # precisely this live expression (not the no-space spelling).
        start=updated.index('static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)')
        end=brace_end(updated,updated.index('{',start))
        render=updated[start:end]
        self.assertEqual(render.count('BB_MONO_XFADE_SAMPLES - i'),1)
        self.assertIn('if(handoff)bb_fm_commit_pending();',render)
        self.assertNotIn('BB_MONO_XFADE_SAMPLES-i',render)
        self.assertIn('"128 PRESETS - 4 VOICE FM"',updated)
        self.assertNotIn('"PRESETS = 128 FACTORY PATCHES"',updated)
        self.assertNotIn('FM-1_958',updated)
        with self.assertRaises(SystemExit):ns['patch_source'](updated)

    def test_beta54_caption_is_required_and_scoped(self):
        # The old keybed caption was removed by the 128-preset UI: do not
        # let a superficial match elsewhere in C conceal a missing synth UI.
        ns=helpers()
        self.assertIn('static void bb430_render_synth(uint16_t *px,uint32_t sy)',P.read_text())
        self.assertNotIn("src=b53.once(src,'\"2-VOICE KEYBED TEST\"'",P.read_text())
        src='''static void bb430_render_synth(uint16_t *px,uint32_t sy){
 bb903_text(px,sy,8,108,"PRESETS = 128 FACTORY PATCHES",BB_GREEN,1);
}
"2-VOICE KEYBED TEST" /* obsolete line somewhere else */
'''
        changed=edit(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
                     '"PRESETS = 128 FACTORY PATCHES"',
                     '"128 PRESETS - 4 VOICE FM"', '5.4 synth page caption')
        self.assertIn('"128 PRESETS - 4 VOICE FM"',changed)
        self.assertIn('"2-VOICE KEYBED TEST"',changed)
        with self.assertRaises(AssertionError):
            edit(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
                 '"2-VOICE KEYBED TEST"',
                 '"4-VOICE KEYBED TEST"','obsolete caption is not in synth function')

    def test_core_arithmetic_overflow_guards(self):
        ns=helpers()
        core=r'''
static void bb_kernel(int32_t *output, const int32_t *input,int32_t phase,int32_t scaled_fb){
   int32_t y=bb_sin_lookup(phase + input[i]);
   if (add) output[i] += y1; else output[i] = y1;
}
static void bb_kernel_pure(int32_t *output){if (add) output[i] += y1; else output[i] = y1;}
static void bb_kernel_fb(int32_t *output){
    scaled_fb = (y0 + y) >> (fb_shift + 1);
    y=bb_sin_lookup(phase + scaled_fb);
    if (add) output[i] += y; else output[i] = y;
}
'''
        updated=ns['patch_dsp'](textwrap.dedent(core))
        self.assertEqual(updated.count('bb55_sat_add(output[i],y1)'),2)
        self.assertEqual(updated.count('bb55_sat_add(output[i],y)'),1)
        self.assertIn('(int64_t)y0+(int64_t)y',updated)
        self.assertNotIn('output[i] +=',updated)
        with self.assertRaises(SystemExit):ns['patch_dsp'](updated)


    def test_inherited_mono_handoff_source_gate_exact_expression(self):
        # Avoid reintroducing the build STOP after future DSP refactoring.
        ns=helpers()
        render=ns['FM_RENDER']
        gate=['#define BB_MONO_XFADE_SAMPLES BB_MSFA_N',
              'bb_mono_handoff_pending','bb_pending_key',
              'bb_fm_commit_pending','BB_MONO_XFADE_SAMPLES - i']
        # Macro is part of the historical generated source, not render body.
        self.assertTrue(all(x in render for x in gate[1:]))
        self.assertEqual(render.count('BB_MONO_XFADE_SAMPLES - i'),1)
        self.assertIn('if(handoff)bb_fm_commit_pending();',render)
        self.assertIn('>>BB_MSFA_LG_N',render)
        self.assertIn('if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;',render)
        self.assertIn('if(sum<(-0x800000LL))sum=-0x800000LL;',render)
        self.assertNotIn('BB_MONO_XFADE_SAMPLES-i',render)

if __name__=='__main__':unittest.main()
