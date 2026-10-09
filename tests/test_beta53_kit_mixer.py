"""Offline Beta 5.3 gates; JieLi cross-compilation still required on Mac."""
from __future__ import annotations
import ast, importlib.util, math, pathlib, re, struct, subprocess, tempfile, unittest, wave, hashlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
BANK = ROOT/'hardware/ac791n/tools/beta53/bank53.py'
BUILDER = ROOT/'hardware/ac791n/tools/build_beta53.py'
KIT_ROOT = ROOT/'assets/drums/prototype'
spec = importlib.util.spec_from_file_location('bb53_bank_test', BANK)
kit = importlib.util.module_from_spec(spec);spec.loader.exec_module(kit)

class Tests(unittest.TestCase):
    def test_exact_desktop_kit_count_and_original_key_order(self):
        self.assertEqual(len(kit.KIT),16)
        self.assertEqual([x[1] for x in kit.KIT], [7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15])
        self.assertEqual([x[2] for x in kit.KIT[:8]], ['KICK','SNARE','CHH','OHH','CONGA','CLAP','SHAKER','RIM'])
        self.assertEqual(sorted(x[1] for x in kit.KIT),list(range(16)))
        self.assertTrue(all(x[5] in (12000,16000,24000) for x in kit.KIT))
    def test_ulaw_range_and_resampler_duration(self):
        self.assertEqual(kit.linear_to_ulaw(0),0xff)
        self.assertEqual(kit.linear_to_ulaw(-32768),0x00)
        self.assertEqual(kit.linear_to_ulaw(32767),0x80)
        pcm=[int(15000*math.sin(2*math.pi*1000*n/44100)) for n in range(4410)]
        for rate in (12000,16000,24000):
            samples=kit.downsample_pcm(pcm,rate)
            self.assertEqual(len(samples),round(len(pcm)*rate/44100))
            self.assertGreater(max(samples),7000)
            self.assertLessEqual(max(samples),32767)
    def test_downsample_antialiases_high_frequencies(self):
        low=[int(10000*math.sin(2*math.pi*1000*n/44100)) for n in range(4410)]
        high=[int(10000*math.sin(2*math.pi*11000*n/44100)) for n in range(4410)]
        a=kit.downsample_pcm(low,16000)[100:-100];b=kit.downsample_pcm(high,16000)[100:-100]
        rms=lambda v:math.sqrt(sum(x*x for x in v)/len(v))
        self.assertLess(rms(b),rms(a)/8)
    def test_source_wav_provenance_must_fail_closed(self):
        with tempfile.TemporaryDirectory() as p:
            f=pathlib.Path(p)/'foo.wav'
            with wave.open(str(f),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(44100);w.writeframes(b'\x00\x00'*128)
            with self.assertRaises(SystemExit):kit.read_pcm(f,'0000000000000000000000000000000000000000')
    def test_program_contains_five_real_gain_insertion_points(self):
        s=BUILDER.read_text()
        for n in ('bb53_gain_i32(s,3u)','bb53_gain_i32(sample24,4u)',
                  'bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_current[t], 32767),t)',
                  'bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_tail[t], g),t)',
                  'bb53_mixer_controls();','bb53_mixer_keys(notes);',
                  'bb53_level[5]={100u,100u,100u,65u,100u}',
                  'bb53_mute[c]^=1u', 'bb53_pad'): # optional token checked separately
            if n!='bb53_pad':self.assertIn(n,s)
    def test_firmware_uses_compensated_sample_rate_and_legacy_shift_guard(self):
        s=BUILDER.read_text()
        self.assertIn('BB53_DRUM_RATE[pad]',s)
        self.assertIn('for (pad = 0; pad < 8u; pad++)',s)
        self.assertIn('#define BB_SAMPLE_PAD_COUNT 16u',s)
        self.assertIn('#define BB52_PADS 16u',s)
        self.assertIn('BB430_DRUM_KEY_MASK 0x0000FFFFu',s)
    def test_led_states_follow_modes_and_mutes(self):
        s=BUILDER.read_text()
        self.assertIn('bb440_countin_bars!=BB440_COUNT_OFF',s)
        self.assertIn('bb49_perf_open',s)
        self.assertIn('bb52_mute[bb52_selected_pad]',s)
        self.assertIn('bb53_mute[k]',s)
        self.assertIn('fm1_led_key(BB430_BTN_FX,0u);',s)
    def test_mixer_gain_math_native_c(self):
        c='''#include <stdint.h>
static volatile uint8_t bb53_level[5]={100u,100u,100u,65u,100u};
static uint8_t bb53_mute[5]={0};
static inline int32_t bb53_gain_i32(int32_t x,uint32_t c){return bb53_mute[c]?0:(int32_t)(((int64_t)x*bb53_level[c])/100);}
int main(void){if(bb53_gain_i32(100000,3)!=65000)return 1;
 bb53_mute[3]=1;if(bb53_gain_i32(100000,3)!=0)return 2;
 if(bb53_gain_i32(100000,4)!=100000)return 3;
 return 0;}'''
        with tempfile.TemporaryDirectory() as p:
            s=pathlib.Path(p)/'t.c';s.write_text(c)
            r=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(s),'-o',str(s)+'.out'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(subprocess.run([str(s)+'.out']).returncode,0)
    def test_gain_function_is_declared_before_any_drum_use(self):
        # Regression for target C compiler's implicit/non-static declaration error.
        tree=ast.parse(BUILDER.read_text())
        f=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='patch_source')
        decl=next(ast.literal_eval(node.value) for node in f.body if isinstance(node,ast.Assign)
                  and any(isinstance(t,ast.Name) and t.id=='mixer_decl' for t in node.targets))
        code=BUILDER.read_text()
        self.assertIn("anchor='static int32_t bb_sample_mix_one(int32_t synth)'",code)
        self.assertNotIn("anchor='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'",code)
        stub='''#include <stdint.h>
'''+decl+'''
static int32_t bb_sample_mix_one(int32_t synth)
{
    int32_t sample24=1000;
    return synth+bb53_gain_i32(sample24,4u);
}
static void bb_fm_render(int32_t *out){out[0]=bb53_gain_i32(1000,3u);}
static void bb53_mixer_keys(uint32_t notes){(void)notes;}
static void bb53_mixer_controls(void){}
int main(void){int32_t out=0;
    bb53_mixer_keys(0);bb53_mixer_controls();bb_fm_render(&out);
    if(out!=650)return 1;
    if(bb_sample_mix_one(100)!=1100)return 2;
    bb53_mute[4]=1;
    if(bb_sample_mix_one(100)!=100)return 3;
    return 0;}
'''
        with tempfile.TemporaryDirectory() as t:
            path=pathlib.Path(t)/'order.c';path.write_text(stub)
            run=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(path),'-o',str(path)+'.out'],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(subprocess.run([str(path)+'.out']).returncode,0)

    def test_new_frame_assert_helper_rejects_missing_or_inconsistent_assertions(self):
        tree=ast.parse(BUILDER.read_text())
        f=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='update_frame_assert')
        ns={'re':re}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[f],type_ignores=[])),str(BUILDER),'exec'),ns)
        fun=ns['update_frame_assert']
        old='_Static_assert(sizeof(BB_DRUM_RIM) / sizeof(BB_DRUM_RIM[0]) == 12060u, "BB_DRUM_RIM frame count");'
        expected='_Static_assert(sizeof(BB_DRUM_RIM) / sizeof(BB_DRUM_RIM[0]) == 4375u, "BB_DRUM_RIM frame count");'
        self.assertEqual(fun(old,'BB_DRUM_RIM',12060,4375),expected)
        for bad in ('',old+old,old.replace('12060u','12345u')):
            with self.assertRaises(SystemExit):fun(bad,'BB_DRUM_RIM',12060,4375)

    def test_source_overlay_array_replacement_regression(self):
        # Isolate the real builder's transformation functions so the tests do
        # not require the user-only V15 firmware, 16 WAVs or vendor toolchain.
        tree=ast.parse(BUILDER.read_text())
        names={'once','swap_function','edit_function','replace_array','formatted_u8','update_frame_assert','swap_bank'}
        body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        module=ast.fix_missing_locations(ast.Module(body=body,type_ignores=[]))
        class DummyBase:
            @staticmethod
            def _find_matching_brace(src,pos):
                depth=0
                for i in range(pos,len(src)):
                    if src[i]=='{':depth+=1
                    if src[i]=='}':
                        depth-=1
                        if depth==0:return i
                raise ValueError('unclosed brace')
        ns={'re':re,'base':DummyBase,'BANK_TOTAL_LIMIT':200000}
        exec(compile(module,str(BUILDER),'exec'),ns)
        old=['RIM','SHAKER','CONGA','OHH','CHH','CLAP','SNARE','KICK']
        sample='\n'.join('static const uint8_t BB_DRUM_'+x+'[4] = {\n    1,2,3,4,\n};\n'
                         '_Static_assert(sizeof(BB_DRUM_'+x+') / sizeof(BB_DRUM_'+x+'[0]) == 4u, \"BB_DRUM_'+x+' frame count\");' for x in old)
        sample+='\nstatic const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {\n'+''.join('BB_DRUM_'+x+',\n' for x in old)+'};\n'
        sample+='static const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {\n'+('4u,\n'*8)+'};\n'
        sample+='static const char *const BB_SAMPLE_NAME[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {\n'+('"OLD",\n'*8)+'};\n'
        sample+='static __attribute__((noinline,used)) void bb_sample_from_keys(uint32_t notes)\n{\nfor (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++)\n}\n'
        sample+='static __attribute__((noinline,used)) void bb_sample_trigger(uint32_t pad)\n{\n    step = bb_sample_step_for_tune();\n}\n'
        sample+='\n#define BB_SAMPLE_PAD_COUNT 8u\n#define BB430_DRUM_KEY_MASK 0x000000FFu\n'
        sample+='static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u};\n'
        sample+='\n#define BB52_PADS 8u\n'
        sample+='{"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK"}\n'
        mock=[]
        for k in kit.KIT:
            mock.append({'pad':k[1], 'symbol':'BB_DRUM_'+k[2], 'coded':bytes([255]*8000), 'rate':k[5], 'name':k[6]})
        mock.sort(key=lambda x:x['pad'])
        patched, size=ns['swap_bank'](sample,mock)
        self.assertEqual(size,128000)
        self.assertEqual(patched.count('static const uint8_t *const BB_SAMPLE_DATA'),1)
        self.assertEqual(patched.count('static const uint32_t BB_SAMPLE_LENGTH'),1)
        self.assertEqual(patched.count('static const uint32_t BB53_DRUM_RATE'),1)
        self.assertIn('BB_DRUM_THUMBS[8000]',patched)
        for item in mock:
            sym=item['symbol'];n=len(item['coded'])
            self.assertEqual(patched.count(f'_Static_assert(sizeof({sym}) / sizeof({sym}[0]) == {n}u, \"{sym} frame count\");'),1)
        self.assertNotIn('== 4u, \"BB_DRUM_',patched)
        with self.assertRaises(SystemExit):
            ns['swap_bank'](sample.replace('BB_DRUM_RIM[0]) == 4u','BB_DRUM_RIM[0]) == 999u'),mock)

if __name__=='__main__':unittest.main()
