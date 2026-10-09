"""Beta 4.7.1 source-integrity, real-patch fixture and C allocator simulations."""
import ast
import pathlib
import subprocess
import tempfile
import types
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
B47=ROOT/'hardware/ac791n/tools/build_beta47.py'
B471=ROOT/'hardware/ac791n/tools/build_beta471.py'


def extract(path,names):
    tree=ast.parse(path.read_text())
    body=[]
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in names:body.append(n)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names:body.append(n)
    return compile(ast.Module(body=body,type_ignores=[]),str(path),'exec')


def find_brace(s,op):
    depth=0
    for i in range(op,len(s)):
        if s[i]=='{':depth+=1
        elif s[i]=='}':
            depth-=1
            if depth==0:return i
    raise ValueError('unclosed test function')

b47=types.SimpleNamespace()
b47ns={'base':types.SimpleNamespace(_find_matching_brace=find_brace)}
exec(extract(B47,['once','cfunc','patch_poly_source','POLY_GLOBALS','POLY_HELPERS']),b47ns)
for n in ['once','cfunc','patch_poly_source']:
    setattr(b47,n,b47ns[n])
ns={'base':types.SimpleNamespace(_find_matching_brace=find_brace),'b47':b47}
exec(extract(B471,['exact','change_c_function','patch_beta471_source',
                   'RETRIGGER_GLOBALS','RETRIGGER_HELPERS','EXTRA_RENDER_OLD','EXTRA_RENDER_NEW']),ns)
BASE=r'''
const char *a="BBOY STARTUP 946";
const char *b="SEQ DESKTOP PARITY 946";
const char *c="FM1 FACTORY VOICES 8 946";
const char *d="FM HELD NOTE CAPTURE 945";
const char *id="FM-1_946";
static bb_msfa_voice_t bb_voice;
static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    for (b=0; b<BB_HALF_FRAMES/BB_MSFA_N;b++) {
        if (active) bb_msfa_voice_compute(&bb_voice,bb_msfa_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;
        for (i=0;i<BB_MSFA_N;i++) {
            int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;
            out[i]=s;
        }
    }
}
static __attribute__((noinline,used)) void bb_audio_stop(void)
{
    for (i = 0; i < sizeof(bb_voice); i++) ((uint8_t *)&bb_voice)[i] = 0;
}
static uint32_t bb_first_key(uint32_t bits){return bits;}
static void bb430_silence_input_edges(uint32_t notes)
{
    bb_fm_from_keys(0u);
}
static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SYNTH) {
        bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(0u); bb_fm_from_keys(notes); return;
    }
}
static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,8,86,"27-KEY FM PERFORMANCE",BB_WHITE,1);
}
static void bb430_seq_keys(uint32_t notes){ old_mono_seq_unchanged(); }
'''

class SourceSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b47=b47.patch_poly_source(BASE)
        cls.b471=ns['patch_beta471_source'](cls.b47)
    def test_identity_exactly_promoted(self):
        self.assertIn('FM-1_9471',self.b471)
        self.assertIn('BBOY STARTUP 9471',self.b471)
        self.assertIn('SEQ DESKTOP PARITY 9471',self.b471)
        self.assertNotIn('FM-1_947"',self.b471)
    def test_all_factory_patches_retained(self):
        self.assertIn('FM1 FACTORY VOICES 8 946',self.b471)
        self.assertIn('BB46_FACTORY_VCED[bb46_factory_index]',self.b471)
    def test_seq_not_modified(self):
        self.assertEqual(self.b471.split('static void bb430_seq_keys')[1],BASE.split('static void bb430_seq_keys')[1])
    def test_primary_handoff_not_cancelled_by_route(self):
        self.assertIn('if (bb_prev_notes) bb_fm_from_keys(0u);',self.b471)
    def test_secondary_handoff_fades_prior_to_reinit(self):
        s=self.b471
        self.assertLess(s.index('bb47_extra_block[i]=(int32_t)'),s.index('bb_msfa_voice_init(&bb47_extra_voice,',s.index('bb47_extra_block[i]=(int32_t)')))
    def test_reapply_fail_closed(self):
        with self.assertRaises(SystemExit):ns['patch_beta471_source'](self.b471)
    def test_unknown_c_structure_rejected(self):
        with self.assertRaises(SystemExit):ns['patch_beta471_source'](self.b47.replace('bb47_poly_all_off','no_known_func'))
    def test_source_patch_is_not_firmware(self):
        self.assertNotIn('.fwsc',str(B471))

class SimulatedHardwareTests(unittest.TestCase):
    def test_compiled_c_model_under_fast_retriggers(self):
        # Simulates MSFA release tails staying active after physical keyup.
        # Runs the EXACT allocator and fade-loop C from the actual builder.
        model=r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BB_MSFA_N 64u
#define BB46_FACTORY_COUNT 8u
#define BB_DX7_VOICE_BANK dummy_bank
static const uint8_t p0[155]={0};
static const uint8_t *const BB46_FACTORY_VCED[8]={p0,p0,p0,p0,p0,p0,p0,p0};
static const uint8_t *const dummy_bank[5]={p0,p0,p0,p0,p0};
static uint8_t bb46_factory_index=0u;
static uint8_t bb_patch_index=0u;
typedef struct { uint8_t initialised,held,key,active; } bb_msfa_voice_t;
static bb_msfa_voice_t bb_voice;
static uint8_t bb_pending_key=0xFFu, bb_mono_handoff_pending;
static void bb_msfa_voice_init(bb_msfa_voice_t*v,const uint8_t*p,uint8_t key,uint8_t vel)
{(void)p;(void)vel;v->initialised=1u;v->held=1u;v->active=1u;v->key=key;}
static void bb_msfa_voice_keyup(bb_msfa_voice_t*v){v->held=0u; /* release tail stays ACTIVE */}
static int bb_msfa_voice_active(const bb_msfa_voice_t*v){return v->active;}
static void bb_fm_note_on(uint32_t key){
    if (bb_voice.active){bb_pending_key=(uint8_t)key;bb_mono_handoff_pending=1u;}
    else bb_msfa_voice_init(&bb_voice,p0,(uint8_t)(53u+key),100u);
}
static void bb_fm_note_off_key(uint32_t key){
    if (bb_voice.initialised&&bb_voice.held&&bb_voice.key==(uint8_t)(53u+key))
        bb_msfa_voice_keyup(&bb_voice);
}
''' + b47ns['POLY_GLOBALS'] + ns['RETRIGGER_GLOBALS'] + ns['RETRIGGER_HELPERS'] + r'''
static void advance_block(void){
    uint32_t i;
    int32_t bb47_extra_block[BB_MSFA_N];
    if(bb_mono_handoff_pending){
        uint8_t target=bb_pending_key;
        bb_pending_key=0xFFu;bb_mono_handoff_pending=0u;
        bb_msfa_voice_init(&bb_voice,p0,(uint8_t)(53u+target),100u);
    }
    if (bb_msfa_voice_active(&bb47_extra_voice))
        for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 12000;
    else for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 0;
''' + ns['EXTRA_RENDER_NEW'].split('else for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 0;',1)[1] + r'''
    (void)bb47_extra_block;
}
#define CHECK(c,n) do{ if(!(c)){fprintf(stderr,"FAIL line %d code %d\n",__LINE__,n);return n;} }while(0)
int main(void){
    /* Immediate same-key retrigger through a still-sounding release tail. */
    bb47_poly_keys(1u<<4);
    CHECK(bb_voice.held && bb_voice.key==57u,1);
    bb47_poly_keys(0u);
    CHECK(bb_voice.active&&!bb_voice.held,2);
    bb47_poly_keys(1u<<4);
    /* Free second voice wins before recycling first tail. */
    CHECK(bb47_second_key==4u && bb47_extra_voice.held,3);
    bb47_poly_keys(0u); /* Both are now RELEASE TAILS. */
    bb47_poly_keys(1u<<4);
    CHECK(bb_mono_handoff_pending && bb47_primary_key==4u,4);
    advance_block();
    CHECK(bb_voice.held && bb_voice.key==57u && !bb_mono_handoff_pending,4);
    /* Repeated presses may never be dropped just for lingering release tails. */
    for(int n=0;n<10;n++){
        bb47_poly_keys(0u);
        bb47_poly_keys(1u<<4);
        CHECK(bb47_primary_key==4u,5);
        advance_block();
        CHECK(bb_voice.held && bb_voice.key==57u,6);
    }
    bb47_poly_all_off(0u);
    /* Two held notes are NEVER stolen by a third. */
    memset(&bb_voice,0,sizeof(bb_voice));
    memset(&bb47_extra_voice,0,sizeof(bb47_extra_voice));
    bb47_poly_keys((1u<<2)|(1u<<7));
    CHECK(bb_voice.held && bb47_extra_voice.held,7);
    bb47_poly_keys((1u<<2)|(1u<<7)|(1u<<11));
    CHECK(bb47_primary_key==2u && bb47_second_key==7u,8);
    /* Primary held, extra released: schedule reuse of second even while active. */
    bb47_poly_keys(1u<<2);
    bb47_poly_keys((1u<<2)|(1u<<9));
    CHECK(bb47_second_key==9u && bb471_extra_pending_key==9u,9);
    advance_block();
    CHECK(bb47_extra_voice.held && bb47_extra_voice.key==62u && bb471_extra_pending_key==0xFFu,10);
    /* If release arrives before audio callback, cancel queued start. */
    bb47_poly_keys(1u<<2);
    bb47_poly_keys((1u<<2)|(1u<<9));
    bb47_poly_keys(1u<<2);
    CHECK(bb471_extra_pending_key==0xFFu,11);
    advance_block();
    CHECK(!bb47_extra_voice.held,12);
    /* Same cancel rule applies to primary mono handoff. */
    bb47_poly_all_off(0u);
    bb47_poly_keys(1u<<6);
    CHECK(bb_mono_handoff_pending && bb47_primary_key==6u,13);
    bb47_poly_keys(0u);
    CHECK(!bb_mono_handoff_pending && bb47_primary_key==0xFFu,14);
    advance_block();
    CHECK(!bb_voice.held,15);
    /* Stop/navigation clears pending second voice. */
    bb47_poly_keys(1u<<6);
    bb47_poly_all_off(0u);
    CHECK(bb47_primary_key==0xFFu && bb47_second_key==0xFFu && bb471_extra_pending_key==0xFFu,16);
    puts("PASS: rapid retrigger, 2 held notes, released-tail reuse, early cancel, navigation reset");
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            exe=pathlib.Path(d)/'voice_test'
            cp=subprocess.run(['cc','-std=c11','-Werror','-Wall','-Wextra','-Wno-unused-variable','-Wno-unused-function',
                               '-x','c','-','-o',str(exe)],input=model,text=True,capture_output=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

if __name__=='__main__':unittest.main()
