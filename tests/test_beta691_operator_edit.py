"""Beta691 synth/bass 6-op EDIT: source safety + compiled sparse VCED tests."""
from __future__ import annotations
import unittest,sys,tempfile,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta691_operator_edit as p
import beta690_env as env
import test_beta690_env as baseline

FM_STUB=r'''static volatile uint8_t bb46_factory_index;
static uint8_t factory_test_vced[155u];
static const uint8_t *bb54_voice_data(void){return factory_test_vced;}
static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)
{
    bb_msfa_voice_init(&bb_voice,bb54_voice_data(),(uint8_t)(53u+key),100u);
}
static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)
{
    uint32_t pick=0u,k=0u;
    bb_msfa_voice_init(bb55_voice[pick],bb54_voice_data(),(uint8_t)(53u+k),100u);
    (void)notes;
}
static void bb_patch_select_steps(int32_t steps)
{
    int32_t n=(int32_t)bb46_factory_index+steps;
    while(n<0)n+=128;
    bb46_factory_index=(uint8_t)(n%128);
}
'''

def fixture():
    src=env.patch(baseline.fixture())
    # Real generated FM symbols are omitted from the previous screen-only
    # tests. Add their actual two voice-data call sites and preset selector.
    return FM_STUB+'\n'+src

class OperatorEdit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=fixture();cls.after=p.patch(cls.before)

    def test_markers_and_safety(self):
        p.validate(self.after)
        self.assertNotIn('FM-1_987',self.after)
        self.assertEqual(self.after.count('"'+p.FEATURE+'"'),1)

    def test_note_on_data_all_six_fm_voices(self):
        for sig in (p.FM_START,p.FM_POLY):
            self.assertEqual(p.cdef(self.after,sig)[2].count('bb691_fm_voice_data()'),1)
        self.assertIn('bb691_apply_bass(patch,(uint32_t)bb65_preset);',p.cdef(self.after,p.BASS_PATCH)[2])
        self.assertIn('bb691_init();',p.cdef(self.after,p.INIT)[2])

    def test_no_audio_seq_touch(self):
        for sig in p.PROTECTED:
            if sig in self.before:
                self.assertEqual(p.cdef(self.before,sig)[2],p.cdef(self.after,sig)[2],sig)

    def test_editor_modal_behaviour(self):
        btn=p.cdef(self.after,p.BUTTON)[2]
        self.assertIn('bb430_page==BB430_PAGE_SYNTH || bb430_page==BB65_PAGE_BASS',btn)
        self.assertIn('if(bb691_open)bb691_open=0u;',btn)
        self.assertIn('bb691_bass=(uint8_t)(bb430_page==BB65_PAGE_BASS);',btn)
        self.assertIn('if(bb691_open){',btn)
        self.assertIn('if(p&(1u<<BB690_BTN_ENV) && bb691_open)bb691_open=0u;',btn)
        self.assertIn('if(p&(1u<<BB686_BTN_LFO) && bb691_open)bb691_open=0u;',btn)
        self.assertIn('else if(bb690_open) bb690_render(px,sy);',p.cdef(self.after,p.RENDER)[2])

    def test_knobs_select_and_global(self):
        body=p.cdef(self.after,'static void bb691_controls(void)')[2]
        for x in ('BB40_ENC_SELECT','BB40_ENC_PRESETS','BB40_ENC_K1','BB40_ENC_K2','BB40_ENC_K3','BB40_ENC_K4','BB40_ENC_ALGORITHM'):
            self.assertIn(x,body)
        self.assertIn('maxval=i?7u:31u',body)
        self.assertIn('edits[24u]=(uint8_t)v;patch[134u]=(uint8_t)v;',body)
        self.assertIn('if(v<0)v=0;',body)
        self.assertIn('bb691_fm_dirty[bb46_factory_index]=1u;',body)

    def test_reject_second_install_or_unsafe_asset_edit(self):
        with self.assertRaises(SystemExit):p.patch(self.after)
        damaged=self.before.replace('s=bb_sample_mix_one(s);','s=unsafe_mix(s);',1)
        with self.assertRaises(SystemExit):p.patch(damaged)

    def test_build_wrapper_does_not_skip_inherited_patcher(self):
        script=(ROOT/'hardware/ac791n/tools/build_beta691.py').read_text()
        for needle in ("_oldmat()",'base.SEED[\'build_app\']()',"check_linked(app,src)",
                       "'bboy_beta43.c'","'STOP: original FM bank altered'",'MAX_RAM_DATA'):
            if needle!='MAX_RAM_DATA':self.assertIn(needle,script)
        self.assertIn('limit.MAX_RAM_DATA',script)

    def test_compiled_sparse_data_and_original_preset(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('No host C compiler')
        # This runs the unmodified CORE with only required real firmware symbols
        # stubbed, then checks factory bypass, multiple presets, clipping, and
        # per-operator detune/algorithm locations in the MSFA VCED layout.
        code=r'''#include <stdint.h>
#include <assert.h>
#define BB430_BTN_EDIT 6u
static volatile uint8_t bb46_factory_index;
static uint8_t factory[155];
static const uint8_t *bb54_voice_data(void){return factory;}
'''+p.CORE+r'''
int main(void){
    uint8_t bass[155]={0};const uint8_t *v;
    uint32_t i,j;
    bb691_init();
    for(i=0;i<155u;i++)factory[i]=(uint8_t)(i%22u);
    factory[134]=31u;factory[135]=3u;
    v=bb691_fm_voice_data();assert(v==factory); /* transparent */
    bb691_fm_edits[0][0]=78u;bb691_fm_edits[0][1]=31u;
    bb691_fm_edits[0][2]=99u;bb691_fm_edits[0][3]=0u;
    bb691_fm_edits[0][24]=30u;bb691_fm_edits[0][25]=7u;
    bb691_fm_dirty[0]=1u;
    v=bb691_fm_voice_data();
    assert(v!=factory);assert(v[16]==78u && v[18]==31u);
    assert(v[19]==99u && v[20]==0u);
    assert(v[134]==30u && v[135]==7u);
    assert(factory[16]!=(uint8_t)78u && factory[134]==31u);/* immutable original */
    bb46_factory_index=1u;
    assert(bb691_fm_voice_data()==factory); /* other preset untouched */
    bb691_fm_edits[1][4]=51u;bb691_fm_dirty[1]=1u;
    assert(bb691_fm_voice_data()[21u+16u]==51u);
    bb46_factory_index=0u;
    assert(bb691_fm_voice_data()[16]==78u); /* edits survive switch */
    bb691_bass_edits[8][23]=14u; /* op6 detune +7 */
    bb691_bass_edits[8][24]=30u;
    bb691_apply_bass(bass,8u);
    assert(bass[5u*21u+20u]==14u && bass[134u]==30u);
    for(i=0;i<6u;i++)for(j=0;j<4u;j++) {
        /* unedited operator params are transparent */
        assert(bb691_fm_edits[2u][i*4u+j]==255u);
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'core.c';o=Path(d)/'core';f.write_text(code)
            c=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',
                              '-Wno-unused-function',str(f),'-o',str(o)],capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stderr)
            r=subprocess.run([str(o)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)

    def test_compiled_screen_and_encoder_paths(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('No host C compiler')
        # Compile the real new UI and core with the C definitions it depends on.
        # This catches use-before-declaration, missing enum and type errors.
        code=r'''#include <stdint.h>
#include <stdio.h>
#define BB430_BTN_EDIT 6u
#define BB40_ENC_SELECT 0u
#define BB40_ENC_ALGORITHM 1u
#define BB40_ENC_PRESETS 6u
#define BB40_ENC_K1 2u
#define BB40_ENC_K2 3u
#define BB40_ENC_K3 4u
#define BB40_ENC_K4 5u
#define FM1_NENC 7u
#define BB40_ORANGE 1u
#define BB_CYAN 2u
#define BB_GREEN 3u
#define BB_WHITE 4u
#define BB_DIM 5u
static volatile uint8_t bb46_factory_index;
static uint8_t bb65_preset;
static uint8_t factory[155u];
static const uint8_t *bb54_voice_data(void){return factory;}
static struct {int32_t enc_steps[7];}fm1_in;
static void bb903_text(uint16_t *p,uint32_t s,int x,int y,const char *txt,int color,int font){
 (void)p;(void)s;(void)x;(void)y;(void)txt;(void)color;(void)font;
}
static void bb903_rect(uint16_t *p,uint32_t s,int x,int y,int w,int h,int color){
 (void)p;(void)s;(void)x;(void)y;(void)w;(void)h;(void)color;
}
static void bb40_num3(char out[4],uint32_t n){snprintf(out,4,"%03u",(unsigned)n);}
static void bb430_mark_page(void){}
static void bb_patch_select_steps(int32_t d){
 int32_t n=(int32_t)bb46_factory_index+d;
 while(n<0)n+=128;
 bb46_factory_index=(uint8_t)(n%128);
}
'''+p.CORE+r'''
static void bb65_patch(uint8_t patch[155]){
 uint32_t i;
 for(i=0;i<155u;i++)patch[i]=factory[i];
 bb691_apply_bass(patch,bb65_preset);
}
'''+p.UI+r'''
int main(void){
    uint16_t px[8]={0};
    bb691_init();factory[16]=60;factory[18]=1;factory[20]=7;factory[134]=31;
    fm1_in.enc_steps[BB40_ENC_K1]=5;
    fm1_in.enc_steps[BB40_ENC_ALGORITHM]=-2;
    bb691_controls();
    assert_unused:;
    if(bb691_fm_edits[0][0]!=65u || bb691_fm_edits[0][24]!=29u)return 1;
    bb691_render(px,0u);
    bb691_bass=1u;bb691_selected=6u;
    fm1_in.enc_steps[BB40_ENC_K2]=3;
    bb691_controls();
    if(bb691_bass_edits[0][25]!=3u)return 2;
    bb691_render(px,0u);
    (void)0;
    return 0;
}
'''
        code=code.replace('    assert_unused:;\n','')
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'screen.c';o=Path(d)/'screen';f.write_text(code)
            c=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',
                              '-Wno-unused-function',str(f),'-o',str(o)],capture_output=True,text=True)
            self.assertEqual(c.returncode,0,c.stderr)
            r=subprocess.run([str(o)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)

if __name__=='__main__':unittest.main()
