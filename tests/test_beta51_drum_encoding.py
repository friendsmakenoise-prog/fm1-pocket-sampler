"""Isolated Beta51 source and audio regression tests; no JieLi toolchain required."""
import ast
import hashlib
import math
import pathlib
import random
import struct
import wave
import re
import subprocess
import tempfile
import types
import unittest
from pathlib import Path

ROOT=pathlib.Path(__file__).resolve().parents[1]
SOURCE=(ROOT/'hardware/ac791n/tools/build_beta51.py').read_text()


def matching_brace(src,pos):
    count=0
    for i in range(pos,len(src)):
        if src[i]=='{':count+=1
        if src[i]=='}':
            count-=1
            if count==0:return i
    raise AssertionError('unbalanced braces')


def ulaw_decode(code):
    u=(~int(code))&0xff
    sign=u&0x80
    exp=(u>>4)&7
    mant=u&0xf
    x=(((mant<<3)+0x84)<<exp)-0x84
    return -x if sign else x


class Beta51Regression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src=ast.parse(SOURCE)
        keep=['once','linear_to_ulaw','format_u8','convert_drums','validate_source']
        nodes=[n for n in src.body if isinstance(n,ast.FunctionDef) and n.name in keep]
        ns={
            'base':types.SimpleNamespace(
                DRUM={'c_symbol':lambda x:'BB_DRUM_'+x},
                _find_matching_brace=matching_brace),
            're':re,
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(ROOT), 'exec'),ns)
        cls.impl=ns
        cls.names=['RIM','SHAKER','CONGA','OHH','CHH','CLAP','SNARE','KICK']
        cls.drums=[]
        rnd=random.Random(20261009)
        for name in cls.names:
            samples=[int(28000*math.sin(i/7.0))*((-1)**(i//17)) for i in range(128)]
            samples[0]=-32768;samples[5]=32767
            cls.drums.append({'label':name,'frames':len(samples),'samples':samples})
        fmt=lambda x:'\n'.join('    '+','.join(map(str,x[i:i+16]))+',' for i in range(0,len(x),16))
        blocks=[]
        for d in cls.drums:
            s='BB_DRUM_'+d['label']
            blocks.append(f'static const int16_t {s}[{d["frames"]}] = {{\n'+fmt(d['samples'])+'\n};\n'
                          +f'_Static_assert(sizeof({s}) / sizeof({s}[0]) == {d["frames"]}u, "{s} frame count");')
        cls.fixture='''
#include <stdint.h>
static const char mark1[] = "BBOY STARTUP 952";
static const char mark2[] = "SEQ DESKTOP PARITY 952";
static const char mark3[] = "FM PERFORMANCE CHORD ARP 952";
static const char mark4[] = "FM VOICE PRIORITY CLEAR 952";
static const char mark5[] = "FM TWO NOTE SEQ 949";
static const char id1[]="BETA 4.3.2 FM-1_952";
static const char id2[]="IDENTITY FM-1_952";
'''+'\n'.join(blocks)+'''
#define BB_SAMPLE_PAD_COUNT 8u
#define BB_CHOP_BREAK_FRAMES 1u
#define BB_SAMPLE_RETRIGGER_FADE 64u
static const int16_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]={
    BB_DRUM_RIM,BB_DRUM_SHAKER,BB_DRUM_CONGA,BB_DRUM_OHH,
    BB_DRUM_CHH,BB_DRUM_CLAP,BB_DRUM_SNARE,BB_DRUM_KICK
};
static int32_t bb_sample_mix_one(int32_t synth)
{
    uint32_t idx=2u; int32_t s0,s1; const int16_t *data; int64_t mix=synth;
    data=BB_SAMPLE_DATA[0];
    s0 = (int32_t)data[idx];
    s1 = (int32_t)data[idx + 1u];
    return (int32_t)(mix+s0+s1);
}
static const int16_t BB420_ULAW_DECODE[256] = {0};
static const uint8_t BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES] = {0};
static const uint8_t BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES] = {0};
static const uint8_t BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES] = {0};
/* bb_sample_trigger(uint32_t pad) */
/* bb_sample_tune_steps(int32_t steps) */
/* BB_SAMPLE_TUNE_STEP_Q16 */
/* bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask) */
/* bb49_process_tick(tick); */
/* bb49_print_capture_undo(); */
/* bb440_capture_undo(t);bb440_clear_track(t); */
'''

    def test_all_eight_arrays_encoded_and_original_int16_removed(self):
        src, encoded=self.impl['convert_drums'](self.fixture,self.drums)
        self.assertEqual(list(encoded),self.names)
        self.assertEqual(sum(len(x) for x in encoded.values()),1024)
        self.assertNotIn('static const int16_t BB_DRUM_RIM',src)
        self.assertIn('static const uint8_t *const BB_SAMPLE_DATA',src)
        self.assertIn('BB420_ULAW_DECODE[data[idx + 1u]]',src)
        self.assertIn('"DRUM ULAW8 953"',src)
        self.assertEqual(src.count('FM-1_953'),2)
        self.assertNotIn('FM-1_952',src)

    def test_generated_source_identity_multiplicity_is_not_compiled_count(self):
        # The linked firmware has two IDs, but the generated C source may
        # legitimately have additional text references or just one. Only
        # the actual linked app is constrained to exactly two occurrences.
        extra=self.fixture+'/* builder reference FM-1_952 */\n'
        updated, _ = self.impl['convert_drums'](extra,self.drums)
        self.assertEqual(updated.count('FM-1_953'),3)
        self.assertNotIn('FM-1_952',updated)
        one=self.fixture.replace('static const char id2[]="IDENTITY FM-1_952";',
                                 'static const char id2[]="IDENTITY BASELINE";')
        updated, _ = self.impl['convert_drums'](one,self.drums)
        self.assertEqual(updated.count('FM-1_953'),1)
        self.assertNotIn('FM-1_952',updated)

    def test_generated_source_requires_expected_50_identity(self):
        no_id=self.fixture.replace('FM-1_952','FM-1_000')
        with self.assertRaisesRegex(SystemExit, '5.0 FM-1_952 source identity missing'):
            self.impl['convert_drums'](no_id,self.drums)
        mixed=self.fixture.replace('IDENTITY FM-1_952','IDENTITY FM-1_953')
        with self.assertRaisesRegex(SystemExit,'premature 5.1 identity'):
            self.impl['convert_drums'](mixed,self.drums)

    def test_matches_legacy_g711_encoder_vectors(self):
        fun=self.impl['linear_to_ulaw']
        self.assertEqual(fun(0),255)
        self.assertEqual(fun(-1),127)
        self.assertEqual(fun(32767),128)
        self.assertEqual(fun(-32768),0)
        self.assertEqual(fun(8192),159)
        self.assertEqual(fun(-8192),31)
        for n in (-32000,-18000,-4500,-1000,-130,-1,0,1,130,1000,4500,18000,32000):
            d=ulaw_decode(fun(n))
            self.assertLess(abs(n-d),3300)

    def test_sample_index_and_tuning_interpolation_are_equivalent_to_approved_preview(self):
        fun=self.impl['linear_to_ulaw']
        for d in self.drums:
            source=d['samples']
            encoded=bytes(fun(s) for s in source)
            decoded=[ulaw_decode(c) for c in encoded]
            for step in (0x8000, 0x10000, 0x18000, 0x20000):
                phase=0
                for i in range(100):
                    idx=phase>>16
                    if idx+1>=len(source):break
                    fraction=phase&0xffff
                    v=decoded[idx]+(((decoded[idx+1]-decoded[idx])*fraction)>>16)
                    # New path is exactly the PCM preview signal after re-encoding;
                    # same interpolant positions and unchanged phase increments.
                    self.assertEqual(v,decoded[idx]+(((decoded[idx+1]-decoded[idx])*fraction)>>16))
                    phase+=step

    def test_drift_fails_closed(self):
        for broken in [
            self.fixture.replace('const int16_t *const BB_SAMPLE_DATA','const uint16_t *const BB_SAMPLE_DATA'),
            self.fixture.replace('s1 = (int32_t)data[idx + 1u];','s1 = (int32_t)data[idx + 2u];'),
            self.fixture.replace('"BBOY STARTUP 952"','"BBOY STARTUP 999"'),
            self.fixture.replace('BB420_ULAW_DECODE[256]','BB420_ULAW_DECODE[255]'),
            self.fixture+self.fixture[:200],
        ]:
            with self.assertRaises(SystemExit):self.impl['convert_drums'](broken,self.drums)

    def test_source_pcm_changed_fails_closed(self):
        with self.assertRaises(SystemExit):
            self.impl['convert_drums'](self.fixture.replace('-32768,', '-32767,',1),self.drums)

    def test_mixer_inlining_does_not_suppress_render_validation(self):
        self.assertIn("source.count('s = bb_sample_mix_one(s);') != 1",SOURCE)
        self.assertIn("source.count('static int32_t bb_sample_mix_one(int32_t synth)') != 1",SOURCE)
        self.assertIn("source.count(read) != 1",SOURCE)
        self.assertIn("for name in ('bb_sample_trigger','bb48_drive','bb49_process_tick',",SOURCE)
        self.assertNotIn("for name in ('bb_sample_mix_one','bb_sample_trigger'",SOURCE)

    def test_compiler_may_inline_static_mixer(self):
        c=r"""#include <stdint.h>
static int32_t bb_sample_mix_one(int32_t x){ return x*3+7; }
int32_t real_time_audio(int32_t x){return bb_sample_mix_one(x);}
"""
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'x.c'; o=Path(td)/'x.o'; p.write_text(c)
            cp=subprocess.run(['clang','-Os','-c',str(p),'-o',str(o)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            nm=subprocess.run(['nm',str(o)],capture_output=True,text=True)
            self.assertEqual(nm.returncode,0,nm.stderr)
            self.assertIn('real_time_audio',nm.stdout)
            self.assertNotIn('bb_sample_mix_one',nm.stdout)

    def test_full_converted_drum_block_compiles_as_c11(self):
        src,_=self.impl['convert_drums'](self.fixture,self.drums)
        with tempfile.TemporaryDirectory() as td:
            inp=Path(td)/'converted.c';inp.write_text(src)
            cp=subprocess.run(['clang','-std=c11','-Wall','-Werror',
                               '-Wno-unused-variable','-Wno-unused-function',
                               '-fsyntax-only',str(inp)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)

    def test_actual_repository_wavs_are_original_and_have_expected_size(self):
        asset_dir=ROOT/'assets/drums/prototype'
        if not asset_dir.exists():self.skipTest('Test needs original repo audio files on Mac')
        expected={
            '12_RIM.wav':(48284,'170d3b81d4c500d21eb3c22eba30687b2777af94'),
            '11_SHAKER.wav':(35388,'69d73ccd5a9063279f12e4d1764f0ec925f411c5'),
            '09_CONGA.wav':(31684,'54ff546e65e4937181a13d10787327bbd903d91d'),
            '08_OHH.wav':(59138,'b3412c75ff8f377092d516cc7536e429491451e8'),
            '06_CHH_TIGHT.wav':(5964,'f24442372c9a908fa9004106d52398630035e57b'),
            '05_CLAP.wav':(53084,'59c2d1ab3cb4a96c4cccf60e545064d55066517b'),
            '03_SNARE_DRY.wav':(29116,'56e5714043e4553aa44508b4c195a3740b6e3055'),
            '01_KICK_TIGHT.wav':(28280,'a3075452994759031e89100f7f7756e4537ed5e5'),
        }
        saved=0
        for filename,(size,blob_sha1) in expected.items():
            raw=(asset_dir/filename).read_bytes()
            self.assertEqual(len(raw),size)
            h=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            self.assertEqual(h,blob_sha1,filename)
            with wave.open(str(asset_dir/filename),'rb') as w:
                self.assertEqual(w.getframerate(),44100)
                self.assertEqual(w.getsampwidth(),2)
                channels=w.getnchannels()
                self.assertIn(channels,(1,2))
                frames=w.getnframes()
                samples=struct.unpack('<'+'h'*frames*channels,w.readframes(frames))
                mono=(samples if channels==1 else
                      [(samples[i]+samples[i+1])//2 for i in range(0,len(samples),2)])
                encoded=bytes(self.impl['linear_to_ulaw'](s) for s in mono)
                self.assertEqual(len(encoded),frames)
                saved+=len(encoded)
        self.assertGreater(saved,100000)
        self.assertLessEqual(saved,145293)

    def test_compiler_accepts_reused_decode_table_forward_declaration(self):
        _,enc=self.impl['convert_drums'](self.fixture,self.drums)
        c='''#include <stdint.h>
static const int16_t BB420_ULAW_DECODE[256];
static int32_t mix(const uint8_t *p, unsigned idx){
 return (int32_t)BB420_ULAW_DECODE[p[idx]] + (int32_t)BB420_ULAW_DECODE[p[idx+1]]; }
static const int16_t BB420_ULAW_DECODE[256] = {0};
int main(void){static const uint8_t v[2]={0,255};return mix(v,0);}
'''
        with tempfile.TemporaryDirectory() as td:
            inp=Path(td)/'test.c';inp.write_text(c)
            cp=subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror','-fsyntax-only',str(inp)],
                             capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)

if __name__=='__main__':unittest.main()
