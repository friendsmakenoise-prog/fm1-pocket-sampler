"""Native-C regression harness for 4-voice allocation, stealing and headroom."""
from pathlib import Path
import ast, shutil, subprocess, tempfile, unittest

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta55.py'

def extract_constants():
    node=ast.parse(BUILDER.read_text())
    return {x.targets[0].id:ast.literal_eval(x.value) for x in node.body
            if isinstance(x,ast.Assign) and len(x.targets)==1 and
            isinstance(x.targets[0],ast.Name) and x.targets[0].id in
            ('VOICE_GLOBALS','POLY_OFF','POLY_KEYS','PRIORITY','FM_RENDER')}

class Beta55VoiceEngine(unittest.TestCase):
    def test_native_allocator_priority_and_four_voice_audio(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:self.skipTest('native C11 compiler unavailable')
        c=extract_constants()
        program=r'''
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#define BB_MSFA_N 64u
#define BB_MSFA_OUTPUT_SHIFT 0u
#define BB_HALF_FRAMES 64u
#define BB_MSFA_LG_N 6u
#define BB_MONO_XFADE_SAMPLES 64u
static uint32_t bb50_prev_requested,bb50_note_epoch[27],bb50_epoch;
static uint32_t bb47_poly_prev_notes;
typedef struct {uint8_t initialised,held,key,active; int32_t sample;} bb_msfa_voice_t;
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
 (void)p;(void)vel;v->initialised=1u;v->held=1u;v->active=1u;v->key=midi;v->sample=4000000;started++;
}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->held=0u; /* active release tail */}
static void bb_fm_note_off_key(uint32_t k){(void)k;bb_msfa_voice_keyup(&bb_voice);}
static void bb_fm_start_now(uint32_t k){bb_msfa_voice_init(&bb_voice,bb54_voice_data(),(uint8_t)(53u+k),100u);}
static void bb_fm_commit_pending(void){bb_pending_key=255u;bb_mono_handoff_pending=0u;}
static void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[BB_MSFA_N]){
 for(unsigned i=0;i<BB_MSFA_N;i++)out[i]=v->sample;
}
/* FIX4 restored these live post-FM audio buses. Neutral host fakes keep the
 * allocator/render test focused on voices; FM gain matches the real 65% default. */
static int32_t bb53_gain_i32(int32_t s,uint32_t channel){
 assert(channel==3u);return (int32_t)(((int64_t)s*65LL)/100LL);
}
static int32_t bb_sample_mix_one(int32_t s){return s;}
static int32_t bb440_click_mix_one(int32_t s){return s;}
static int32_t bb_chop_mix_one(int32_t s){return s;}
static int32_t bb40_preview_mix_one(int32_t s){return s;}
static int32_t bb_clip24(int32_t s){
 if(s>0x7fffff)return 0x7fffff;
 if(s<(-0x800000))return -0x800000;
 return s;
}
''' + c['VOICE_GLOBALS'] + c['POLY_OFF'] + c['POLY_KEYS'] + c['PRIORITY'] + c['FM_RENDER'] + r'''
int main(void){
    uint32_t notes=0u;
    for(uint32_t k=0u;k<4u;k++){
        notes|=1u<<k;
        bb47_poly_keys(bb50_priority_mask(notes,0u));
    }
    assert(started==4u);
    for(uint32_t k=0u;k<4u;k++)assert(bb55_key[k]<27u);
    /* A fifth held note gets newest-note priority, NOT five active slots. */
    notes|=1u<<4u;
    bb47_poly_keys(bb50_priority_mask(notes,0u));
    assert(started==5u);
    unsigned active_slots=0u,found_new=0u;
    for(unsigned k=0u;k<4u;k++){
        if(bb55_key[k]<27u)active_slots++;
        if(bb55_key[k]==4u)found_new++;
    }
    assert(active_slots==4u && found_new==1u);
    /* A released envelope is immediately reusable without dropping notes. */
    bb47_poly_all_off(0u);
    notes=1u<<8u;bb47_poly_keys(bb50_priority_mask(notes,0u));
    notes|=1u<<9u;bb47_poly_keys(bb50_priority_mask(notes,0u));
    assert(started==7u);
    /* Dual hot voices now sum in wide arithmetic with 25% headroom. */
    bb47_poly_all_off(0u);
    for(unsigned i=0u;i<4u;i++){bb55_voice[i]->sample=4000000;bb55_voice[i]->active=0u;bb55_fade_left[i]=0u;}
    bb_voice.active=1u;bb47_extra_voice.active=1u;
    int32_t out[BB_HALF_FRAMES*2];
    bb_fm_render(out);
    assert(out[0]==3900000 && out[1]==3900000); /* 6m x 65% FM gain */
    bb55_voice3.active=1u;bb55_voice4.active=1u;
    bb_fm_render(out);
    assert(out[0]==5200000 && out[1]==5200000); /* 16m / 2 x 65% */
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'voice.c';exe=Path(tmp)/'voice';path.write_text(program)
            cmd=[cc,'-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(path),'-o',str(exe)]
            r=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)

if __name__=='__main__':unittest.main()
