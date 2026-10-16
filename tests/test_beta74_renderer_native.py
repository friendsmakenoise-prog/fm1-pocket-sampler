"""Native host compiler check of the *actual* 755 six-channel controls/render functions."""
from __future__ import annotations
import re,subprocess,tempfile,unittest,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'hardware/ac791n/tools/beta74_fx_ui_controls.py'
spec=importlib.util.spec_from_file_location('ui',p)
ui=importlib.util.module_from_spec(spec);spec.loader.exec_module(ui)

def function(src,signature):
    m=re.search(re.escape(signature)+r'\s*\{',src)
    if m is None:raise AssertionError(signature+' missing')
    a=src.index('{',m.start());d=0
    for i in range(a,len(src)):
        if src[i]=='{':d+=1
        elif src[i]=='}':
            d-=1
            if d==0:return src[m.start():i+1]
    raise AssertionError('missing closing brace')

STUB=r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#define FM1_NENC 7u
#define BB40_ENC_SELECT 0u
#define BB40_ENC_ALGORITHM 1u
#define BB40_ENC_K1 2u
#define BB40_ENC_K2 3u
#define BB40_ENC_K3 4u
#define BB40_ENC_K4 5u
#define BB40_ENC_PRESETS 6u
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
#define BB430_BLUE 1u
#define BB40_ORANGE 2u
#define BB_RED 3u
#define BB_CYAN 4u
#define BB_DIM 5u
#define BB_WHITE 6u
#define BB430_DARK 7u
#define BB_GREEN 8u
#define BB_YELLOW 9u
typedef struct {int32_t enc_steps[FM1_NENC];} input_t;
static input_t fm1_in;
static uint8_t bb74_layer,bb74_repeat_div,bb74_delay_mode=2,bb74_feedback=32;
static uint8_t bb74_crush_character=62,bb74_master_comp,bb74_duck_attack=10,bb74_duck_release=120;
static uint8_t bb74_duck_source,bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6];
static int8_t bb74_filter[6];
static uint8_t bb53_level[5]={100,100,100,65,100},bb65_level=75;
static uint8_t bb53_mute[5],bb65_muted;
static uint32_t dirty;
static void bb903_mark_full(void){dirty++;}
static void bb903_rect(uint16_t *px,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t color){
 (void)px;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)color;}
static void bb903_text(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t size){
 (void)px;(void)sy;(void)x;(void)y;(void)s;(void)color;(void)size;}
static void bb40_num3(char *out,uint32_t v){(void)snprintf(out,4u,"%03u",(unsigned)(v%1000u));}
'''
MAIN=r'''
int main(void){
 uint16_t screen[1]={0};
 bb74_layer=BB74_LEVEL;fm1_in.enc_steps[BB40_ENC_K1]=-10;
 fm1_in.enc_steps[BB40_ENC_ALGORITHM]=3;
 bb53_mixer_controls();assert(bb53_level[0]==80 && bb65_level==81);
 bb74_layer=BB74_FILTER;fm1_in.enc_steps[BB40_ENC_K1]=-2;
 bb53_mixer_controls();assert(bb74_filter[0]==-10);
 bb74_layer=BB74_COMP;fm1_in.enc_steps[BB40_ENC_K2]=4;
 bb53_mixer_controls();assert(bb74_comp[1]==20);
 bb74_layer=BB74_DUCK;fm1_in.enc_steps[BB40_ENC_PRESETS]=1;
 fm1_in.enc_steps[BB40_ENC_ALGORITHM]=3;
 bb53_mixer_controls();assert(bb74_duck_source==1 && bb74_duck[5]==15);
 bb74_layer=BB74_DELAY;fm1_in.enc_steps[BB40_ENC_K3]=5;
 bb53_mixer_controls();assert(bb74_delay[2]==25);
 bb74_layer=BB74_CRUSH;fm1_in.enc_steps[BB40_ENC_K4]=6;
 bb53_mixer_controls();assert(bb74_crush[3]==30);
 bb74_layer=BB74_MASTER;fm1_in.enc_steps[BB40_ENC_K1]=1;
 fm1_in.enc_steps[BB40_ENC_K2]=3;
 bb53_mixer_controls();assert(bb74_delay_mode==3 && bb74_feedback==38);
 bb74_repeat_div=4;bb430_render_mixer(screen,0);
 bb74_layer=BB74_LEVEL;bb430_render_mixer(screen,0);
 assert(dirty>0);return 0;
}
'''

class Renderer(unittest.TestCase):
    def test_native_compiler_renderer_and_sliders(self):
        previous=(ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c').read_text()
        updated=ui.patch(previous)
        program=STUB+'\n'+function(updated,'static void bb53_mixer_controls(void)')+'\n'+function(updated,'static void bb430_render_mixer(uint16_t *px,uint32_t sy)')+'\n'+MAIN
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'test.c';exe=Path(tmp)/'test';src.write_text(program)
            out=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(out.returncode,0,out.stdout+out.stderr)
            out=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(out.returncode,0,out.stdout+out.stderr)

if __name__=='__main__':unittest.main()
