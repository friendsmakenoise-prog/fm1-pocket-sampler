"""Six-voice POLY pilot: narrow source edits + native six-voice headroom checks."""
from __future__ import annotations
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta58.py'
B55=ROOT/'hardware/ac791n/tools/build_beta55.py'


def brace_end(src,k):
    n=0
    for j in range(k,len(src)):
        if src[j]=='{':n+=1
        elif src[j]=='}':
            n-=1
            if n==0:return j+1
    raise AssertionError('unclosed C definition')

def bounds(src,sig):
    found=[];k=0
    while True:
        a=src.find(sig,k)
        if a<0:break
        k=a+len(sig);j=k
        while j<len(src) and src[j].isspace():j+=1
        if j<len(src) and src[j]=='{':found.append((a,brace_end(src,j)))
        elif j>=len(src) or src[j]!=';':raise SystemExit('STOP: unexpected C declaration layout')
    if len(found)!=1:raise SystemExit('STOP: expected unique function '+sig)
    return found[0]

def func(src,sig):
    a,b=bounds(src,sig);return src[a:b]

def edit(src,sig,old,new,label):
    a,b=bounds(src,sig)
    if src[a:b].count(old)!=1:raise SystemExit('STOP: fixture edit '+label)
    return src[:a]+src[a:b].replace(old,new,1)+src[b:]

def extract_patch():
    tree=ast.parse(BUILDER.read_text())
    names={'once','func','edit','patch_source','validate_source'}
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if len(nodes)!=len(names):raise AssertionError('Beta58 patch functions missing')
    ns={}
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            if n.targets[0].id in {'ADDITIONAL_VOICES','PROMOTE','PRODUCT','RENDER_SIG','ALLOC_SIG','OFF_SIG','PRIOR_SIG','AUDIO_STOP','PERF_RENDER','PERF_CONTROLS','CHORD_SIG','DRUM_CLEAR','DRUM_TAKE','DRUM_WAIT','FM_REC','DRUM_DISPATCH'}:
                ns[n.targets[0].id]=ast.literal_eval(n.value)
    class Fake56:
        _c_function=staticmethod(func)
        edit_c_function=staticmethod(edit)
    class Fake57:
        b56=Fake56
        @staticmethod
        def validate_source(src):
            if '"BBOY STARTUP 961"' not in src or '"DRUM LANE REC SAFE 961"' not in src:
                raise SystemExit('STOP: Beta58 wrong preceding identity')
    ns.update({'b56':Fake56,'b57':Fake57})
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(BUILDER),'exec'),ns)
    return ns


def old_fragments():
    """On Mac, pull the real inherited four-voice fragments from the builder."""
    if not B55.is_file():return None
    tree=ast.parse(B55.read_text())
    required={'VOICE_GLOBALS','POLY_OFF','POLY_KEYS','PRIORITY','FM_RENDER'}
    out={}
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            if n.targets[0].id in required:out[n.targets[0].id]=ast.literal_eval(n.value)
    return out if len(out)==len(required) else None


def fixture(real=False):
    pieces=old_fragments() if real else None
    if pieces:
        globals_=pieces['VOICE_GLOBALS'].replace('"FM FOUR VOICE SAFE DSP 959"','"FM FOUR VOICE SAFE DSP 961"')
        allocator=pieces['POLY_KEYS']
        off=pieces['POLY_OFF']
        priority=pieces['PRIORITY']
        render=pieces['FM_RENDER']
    else:
        globals_=r'''#define BB55_POLY_VOICES 4u
static bb_msfa_voice_t bb55_voice3,bb55_voice4;
static int32_t bb55_block3[BB_MSFA_N],bb55_block4[BB_MSFA_N];
static const char BB55_FM_MARKER[]="FM FOUR VOICE SAFE DSP 961";
static uint8_t bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u};
static uint8_t bb55_fade_left[BB55_POLY_VOICES];
static bb_msfa_voice_t *const bb55_voice[BB55_POLY_VOICES]={
    &bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4
};'''
        allocator='''static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes){
    uint32_t pick=BB55_POLY_VOICES;
    if(pick==BB55_POLY_VOICES){bb55_key[0]=0u;}
    if(notes)bb55_voice[pick]->active=0u;
    bb55_key[pick]=255u;
}'''
        off='''static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes){
    uint32_t i;
    for(i=0u;i<BB55_POLY_VOICES;i++)bb55_key[i]=255u;
    (void)notes;
}'''
        priority='''static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced){
    uint32_t requested=(physical|sequenced);uint32_t count=0u,filled=0u;
    if(count<=BB55_POLY_VOICES)return requested;
    if(filled>=BB55_POLY_VOICES)return requested;
    return requested;
}'''
        render=r'''static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t i,pos=0u,j,active;
    const int32_t master=(int32_t)bb_master_q12;
    uint8_t handoff=0u;
        if(bb_msfa_voice_active(&bb55_voice4))bb_msfa_voice_compute(&bb55_voice4,bb55_block4);
        else for(i=0u;i<BB_MSFA_N;i++)bb55_block4[i]=0;
        active=(uint32_t)bb_msfa_voice_active(&bb_voice)+
               (uint32_t)bb_msfa_voice_active(&bb47_extra_voice)+
               (uint32_t)bb_msfa_voice_active(&bb55_voice3)+
               (uint32_t)bb_msfa_voice_active(&bb55_voice4);
    for(i=0u;i<BB_MSFA_N;i++,pos++){
        int32_t raw[BB55_POLY_VOICES]={
            bb_msfa_block[i]>>BB_MSFA_OUTPUT_SHIFT,
            bb47_extra_block[i]>>BB_MSFA_OUTPUT_SHIFT,
            bb55_block3[i]>>BB_MSFA_OUTPUT_SHIFT,
                bb55_block4[i]>>BB_MSFA_OUTPUT_SHIFT};
        int64_t sum=0;
        for(j=0u;j<BB55_POLY_VOICES;j++)sum+=(int64_t)raw[j];
        if(handoff)sum=(sum*(int64_t)(BB_MONO_XFADE_SAMPLES - i))>>BB_MSFA_LG_N;
        if(active==2u)sum=(sum*3)/4;
        else if(active==3u)sum=(sum*3)/5;
            else if(active>=4u)sum=sum/2;
        int32_t s=bb53_gain_i32((int32_t)sum,3u);
        s=bb_sample_mix_one(s);
        s=bb440_click_mix_one(s);
        s=bb_chop_mix_one(s);
        s=bb40_preview_mix_one(s);
        s=(int32_t)(((int64_t)s*(int64_t)master)>>12);
        s=bb_clip24(s);
        out[2u*pos]=s;
        out[2u*pos+1u]=s;
    }
    if(handoff)bb_fm_commit_pending();
}'''
    return '\n'.join([
     '#define BB_MSFA_N 64u',
     'static const char m0[]="BBOY STARTUP 961";',
     'static const char m1[]="SEQ DESKTOP PARITY 961";',
     'static const char m2[]="FM PERFORMANCE CHORD ARP 961";',
     'static const char m3[]="FM VOICE PRIORITY CLEAR 961";',
     'static const char m4[]="FM USER CHORD FOUR 961";',
     'static const char m5[]="DRUM LANE REC SAFE 961";',
     'static const char fact[]="FM FACTORY 128 VOICES 958";',
     'static const char drum[]="BB01 SIXTEEN DRUMS 956";',
     'static const char mixer[]="MIXER REAL FIVE BUS 956";',
     'static const char id[]="BETA 4.3.2 FM-1_961";',
     globals_,off,allocator,priority,render,
     '''static __attribute__((noinline,used)) void bb_audio_stop(void){
    uint32_t i;
    for (i=0u;i<sizeof(bb55_voice4);i++) ((uint8_t *)&bb55_voice4)[i]=0u;
    for (i=0u;i<BB55_POLY_VOICES;i++){bb55_key[i]=255u;bb55_fade_left[i]=0u;}
}''',
     '''static void bb49_perf_controls(void){
    uint32_t n=0u;
    if(k1){n=(int32_t)bb49_mode+k1;while(n<0)n+=4;bb49_mode=(uint8_t)(n%4);bb49_perf_reset();}
}''',
     '''static void bb49_render_perf(uint16_t *px,uint32_t sy){
    bb903_text(px,sy,8u,220u,"CHORD 4 VOICE / SEQ REC 2",BB_DIM,1);
}''',
     '''static void bb430_render_synth(uint16_t *px,uint32_t sy){
    bb903_text(px,sy,8u,200u,"128 PRESETS - 4 VOICE FM",BB_DIM,1);
}''',
     '''static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical){
    if(bb49_mode==2u)return bb56_four_lowest(bb49_chord_pool(physical));return physical;
}''',
     '''static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step){
    uint32_t mapped=bb49_two_lowest(bb49_chord_pool(physical));(void)mapped;
}''',
     '''static void bb440_clear_track(uint32_t track){
    if(track==BB430_TRACK_DR)bb52_clear_all();
}''',
     '''static void bb440_begin_take(uint32_t now){
    if (bb440_rec_mode==BB440_REC_REC) {
        if(track==BB430_TRACK_DR)bb57_clear_selected_drum();
        else bb440_clear_track(track);
    }
}''',
     '''static void bb440_handle_key_event(uint32_t event){
    if(track==BB430_TRACK_DR)bb57_clear_selected_drum();
}''',
     '''static void bb52_dispatch_tick(uint32_t tick){(void)tick;}''',
    ])


class Beta58SixVoiceTests(unittest.TestCase):
    def test_six_voice_overlay_preserves_drum_and_chord_recording(self):
        ns=extract_patch();before=fixture();after=ns['patch_source'](before)
        for sig in (ns['DRUM_CLEAR'],ns['DRUM_TAKE'],ns['DRUM_WAIT'],ns['FM_REC'],ns['CHORD_SIG'],ns['DRUM_DISPATCH'],ns['ALLOC_SIG'],ns['PRIOR_SIG'],ns['OFF_SIG']):
            self.assertEqual(func(before,sig),func(after,sig),sig)
        self.assertIn('FM-1_962',after);self.assertNotIn('FM-1_961',after)
        self.assertIn('#define BB55_POLY_VOICES 6u',after)
        self.assertEqual(after.count('FM SIX VOICE CPU TEST 962'),1)

    def test_audio_mixer_and_mono_handoff_preserved(self):
        ns=extract_patch();after=ns['patch_source'](fixture());r=func(after,ns['RENDER_SIG'])
        calls=['bb53_gain_i32((int32_t)sum,3u)','s=bb_sample_mix_one(s);',
               's=bb440_click_mix_one(s);','s=bb_chop_mix_one(s);',
               's=bb40_preview_mix_one(s);','s=bb_clip24(s);']
        self.assertEqual([r.index(x) for x in calls], sorted(r.index(x) for x in calls))
        self.assertIn('BB_MONO_XFADE_SAMPLES - i',r)
        self.assertIn('if(handoff)bb_fm_commit_pending();',r)

    def test_six_voice_release_init_scratch_and_headroom(self):
        ns=extract_patch();after=ns['patch_source'](fixture())
        for s in ['bb58_voice5,bb58_voice6','bb58_block5','bb58_block6',
                  'if(active==5u)sum=(sum*2)/5;', 'if(active>=6u)sum=sum/3;',
                  'bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u,255u,255u};']:
            self.assertIn(s,after)
        self.assertIn('bb58_voice5',func(after,ns['AUDIO_STOP']))
        self.assertIn('bb58_voice6',func(after,ns['AUDIO_STOP']))

    def test_meter_reads_inherited_peak_and_resets_with_k1_mode(self):
        ns=extract_patch();after=ns['patch_source'](fixture())
        self.assertIn('bb_fm_peak_us=0u;',func(after,ns['PERF_CONTROLS']))
        r=func(after,ns['PERF_RENDER'])
        for x in ['uint32_t us=bb_fm_peak_us;',"peak[4]=0;",'"FMUS"','"POLY6 CHORD4 SEQ2"']:
            self.assertIn(x,r)

    def test_unknown_or_repeated_patch_rejected(self):
        ns=extract_patch();src=fixture()
        with self.assertRaises(SystemExit):ns['patch_source'](src.replace('#define BB55_POLY_VOICES 4u',''))
        with self.assertRaises(SystemExit):ns['patch_source'](src.replace('"BBOY STARTUP 961"','"BBOY STARTUP 959"'))
        with self.assertRaises(SystemExit):ns['patch_source'](ns['patch_source'](src))

    def test_missing_sixth_voice_render_anchor_rejected(self):
        ns=extract_patch();src=fixture().replace('bb55_block4[i]=0;','bb55_block4[i]=1;',1)
        with self.assertRaises(SystemExit):ns['patch_source'](src)

    def test_real_four_voice_source_exact_overlay(self):
        if not old_fragments():self.skipTest('Mac Beta55 builder needed for exact fragment overlay')
        ns=extract_patch();after=ns['patch_source'](fixture(real=True))
        self.assertIn('FM-1_962',after)
        self.assertIn('bb58_voice6',func(after,ns['RENDER_SIG']))

    def test_real_voice_allocator_and_six_mixer_native_c(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc or not old_fragments():self.skipTest('Mac Beta55 builder + native C compiler required')
        ns=extract_patch();s=ns['patch_source'](fixture(real=True))
        def section(sig):return func(s,sig)
        # Extract only the pure voice state + actual allocator/render/priority C,
        # excluding the LCD and firmware platform dependencies.
        a=s.index('/* B-BOY 5.5: experimental four independent MSFA envelopes')
        b=s.index('};',s.index('static bb_msfa_voice_t *const bb55_voice',a))+2
        state=s[a:b]
        prologue=r'''
#include <stdint.h>
#include <assert.h>
#define BB_MSFA_N 64u
#define BB_MSFA_OUTPUT_SHIFT 0u
#define BB_HALF_FRAMES 64u
#define BB_MSFA_LG_N 6u
#define BB_MONO_XFADE_SAMPLES 64u
static uint32_t bb50_prev_requested,bb50_note_epoch[27],bb50_epoch;
static uint32_t bb47_poly_prev_notes;
typedef struct {uint8_t initialised,held,key,active;int32_t sample;} bb_msfa_voice_t;
static bb_msfa_voice_t bb_voice,bb47_extra_voice;
static int32_t bb_msfa_block[BB_MSFA_N],bb47_extra_block[BB_MSFA_N];
static uint8_t bb47_primary_key=255u,bb47_second_key=255u;
static int32_t bb_master_q12=4096;
static uint8_t bb_mono_handoff_pending,bb_pending_key=255u;
static uint8_t patch[155];
static uint32_t started;
static const uint8_t *bb54_voice_data(void){return patch;}
static uint8_t bb_msfa_voice_active(const bb_msfa_voice_t *v){return v->active;}
static void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *p,uint8_t midi,uint8_t vel){
 (void)p;(void)vel;v->initialised=1u;v->held=1u;v->active=1u;v->key=midi;v->sample=2000000;started++;
}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->held=0u;}
static void bb_fm_note_off_key(uint32_t k){(void)k;bb_msfa_voice_keyup(&bb_voice);}
static void bb_fm_start_now(uint32_t k){bb_msfa_voice_init(&bb_voice,bb54_voice_data(),(uint8_t)(53u+k),100u);}
static void bb_fm_commit_pending(void){bb_pending_key=255u;bb_mono_handoff_pending=0u;}
static void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[BB_MSFA_N]){
 for(unsigned i=0;i<BB_MSFA_N;i++)out[i]=v->sample;
}
static int32_t bb53_gain_i32(int32_t s,uint32_t bus){(void)bus;return s;}
static int32_t bb_sample_mix_one(int32_t s){return s;}
static int32_t bb440_click_mix_one(int32_t s){return s;}
static int32_t bb_chop_mix_one(int32_t s){return s;}
static int32_t bb40_preview_mix_one(int32_t s){return s;}
static int32_t bb_clip24(int32_t s){
 if(s>0x7fffff)return 0x7fffff;if(s<(-0x800000))return -0x800000;return s;
}
'''
        program=prologue+state+'\n'+section(ns['OFF_SIG'])+'\n'+section(ns['ALLOC_SIG'])+'\n'+section(ns['PRIOR_SIG'])+'\n'+section(ns['RENDER_SIG'])+r'''
int main(void){
 uint32_t notes=0u;
 for(uint32_t k=0;k<6u;k++){notes|=1u<<k;bb47_poly_keys(bb50_priority_mask(notes,0u));}
 assert(started==6u);
 unsigned active=0u;
 for(unsigned i=0u;i<6u;i++)if(bb55_key[i]<27u)active++;
 assert(active==6u);
 notes|=1u<<6u;
 bb47_poly_keys(bb50_priority_mask(notes,0u));
 assert(started==7u);
 unsigned six=0u,found6=0u;
 for(unsigned i=0u;i<6u;i++){
  if(bb55_key[i]<27u)six++;
  if(bb55_key[i]==6u)found6++;
 }
 assert(six==6u && found6==1u);
 bb47_poly_all_off(0u);
 for(unsigned i=0u;i<6u;i++){
  bb55_voice[i]->active=1u;bb55_voice[i]->sample=2000000;bb55_fade_left[i]=0u;
 }
 int32_t out[BB_HALF_FRAMES*2];
 bb_fm_render(out);
 assert(out[0]==4000000 && out[1]==4000000);
 bb55_voice[5]->active=0u;
 bb_fm_render(out);
 assert(out[0]==4000000);
 bb55_voice[4]->active=0u;
 bb_fm_render(out);
 assert(out[0]==4000000);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'voice.c';exe=Path(tmp)/'voice'
            source.write_text(program)
            proc=subprocess.run([cc,'-std=c11','-O1','-Wall','-Wextra','-Werror',
                        '-fsanitize=undefined',str(source),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            proc=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)

if __name__=='__main__':unittest.main()
