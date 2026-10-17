"""Beta 7.4.1 independently pinned source/UI regression checks (no device access)."""
from __future__ import annotations
import importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta741_duck_source_controls.py'
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm755_source.c'
spec=importlib.util.spec_from_file_location('bb741',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def function(src,signature):
    found=re.search(re.escape(signature)+r'\s*\{',src)
    if not found:raise AssertionError('No function '+signature)
    begin=src.index('{',found.start());depth=0
    for i in range(begin,len(src)):
        if src[i]=='{':depth+=1
        elif src[i]=='}':
            depth-=1
            if depth==0:return src[found.start():i+1]
    raise AssertionError('Unbalanced function '+signature)

def native(code):
    with tempfile.TemporaryDirectory(prefix='bb741_') as td:
        p=Path(td)/'test.c';exe=Path(td)/'test';p.write_text(code)
        cmd=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],capture_output=True,text=True)
        if cmd.returncode:raise AssertionError(cmd.stderr+cmd.stdout)
        run=subprocess.run([str(exe)],capture_output=True,text=True)
        if run.returncode:raise AssertionError(run.stderr+run.stdout)

class Beta741(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=PIN.read_text();cls.new=ctl.patch(cls.old)
    def test_01_exact_755_and_reversible(self):
        self.assertEqual(ctl.sha(self.old),ctl.PARENT_SHA)
        self.assertEqual(ctl.shadow(self.new),self.old)
        self.assertEqual(self.new.count(ctl.MARKER),1)
        with self.assertRaises(ValueError):ctl.patch(self.old+'\n')
    def test_02_only_three_source_changes(self):
        previous=self.old
        for i,(old,new) in enumerate(ctl.REPLACEMENTS):
            self.assertEqual(previous.count(old),1,(i,old[:80]))
            previous=previous.replace(old,new,1)
        self.assertEqual(previous,self.new)
        for marker in ('BB74 MIXER FX UI FOUNDATION 755','BB731 DRUM SELECT FIRST 754',
                       'BB73 STEP ARM ARP WAIT SAFE 753','BBOY COMPLETE MUSICAL ARP 721'):
            self.assertEqual(self.new.count(marker),self.old.count(marker),marker)
        for primitive in ('fl_erase(', 'fl_prog(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.new.count(primitive),self.old.count(primitive),primitive)
    def test_03_preserves_recording_and_sound(self):
        for sig in ('static void bb430_handle_buttons(uint32_t notes)',
                    'static void bb430_route_keys(uint32_t notes)',
                    'static void bb53_mixer_keys(uint32_t notes)',
                    'static void bb440_cycle_rec_mode(void)',
                    'static void bb440_handle_key_event(uint32_t key)',
                    'static uint32_t bb65_arp_pick(uint32_t held)',
                    'static int32_t bb_sample_mix_one(int32_t synth)'):
            if sig not in self.old:continue
            self.assertEqual(function(self.new,sig),function(self.old,sig),sig)
    def test_04_mapped_16_sources_and_safe_mixer_geometry(self):
        render=function(self.new,'static void bb430_render_mixer(uint16_t *px,uint32_t sy)')
        self.assertIn('bb52_pad_labels[BB432_DRUM_KEY_TO_PAD[bb74_duck_source]]',render)
        self.assertIn('bb682_number2(src_id,(uint32_t)bb74_duck_source+1u)',render)
        self.assertIn('if(bb74_repeat_div)',render)
        self.assertIn('UI ONLY - FX INACTIVE',render)
        control=function(self.new,'static void bb53_mixer_controls(void)')
        self.assertIn('next=((int32_t)bb74_duck_source+delta)%16;',control)
        self.assertIn('BB40_ENC_PRESETS',control)
        self.assertIn('BB40_ENC_SELECT,BB40_ENC_ALGORITHM',control)
        self.assertIn('bb74_duck[c]',control)
    def test_05_native_control_rotary_source_and_volume_isolation(self):
        ctrl=function(self.new,'static void bb53_mixer_controls(void)')
        # PRESETS selects source ONLY on DUCK. SIX sliders are separately editable.
        source=r'''#include <stdint.h>
#include <assert.h>
#define FM1_NENC 7u
#define BB40_ENC_K1 0u
#define BB40_ENC_K2 1u
#define BB40_ENC_K3 2u
#define BB40_ENC_K4 3u
#define BB40_ENC_SELECT 4u
#define BB40_ENC_ALGORITHM 5u
#define BB40_ENC_PRESETS 6u
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
static uint8_t bb74_layer=BB74_DUCK,bb74_duck_source=0;
static int8_t bb74_filter[6];
static uint8_t bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6];
static uint8_t bb53_level[5],bb65_level;
static uint8_t bb74_delay_mode=2,bb74_feedback=32,bb74_crush_character=62,bb74_master_comp=0,bb74_duck_attack=10,bb74_duck_release=120;
static struct {int32_t enc_steps[FM1_NENC];} fm1_in;
static int dirty=0;
static void bb903_mark_full(void){dirty++;}
''' + ctrl + r'''
int main(void){
  fm1_in.enc_steps[BB40_ENC_PRESETS]=1;bb53_mixer_controls();assert(bb74_duck_source==1);
  fm1_in.enc_steps[BB40_ENC_PRESETS]=-2;bb53_mixer_controls();assert(bb74_duck_source==15);
  fm1_in.enc_steps[BB40_ENC_PRESETS]=34;bb53_mixer_controls();assert(bb74_duck_source==1);
  fm1_in.enc_steps[BB40_ENC_K1]=2;fm1_in.enc_steps[BB40_ENC_ALGORITHM]=1;
  bb53_mixer_controls();assert(bb74_duck[0]==10 && bb74_duck[5]==5);
  bb74_layer=BB74_LEVEL;fm1_in.enc_steps[BB40_ENC_PRESETS]=3;
  bb53_mixer_controls();assert(bb74_duck_source==1);
  bb74_layer=BB74_MASTER;fm1_in.enc_steps[BB40_ENC_PRESETS]=4;
  bb53_mixer_controls();assert(bb74_duck_source==1 && bb74_duck_attack==18);
  assert(dirty>=5);return 0;
}
'''
        native(source)
    def test_06_native_render_shows_kick_snare_and_last_pad(self):
        render=function(self.new,'static void bb430_render_mixer(uint16_t *px,uint32_t sy)')
        source=r'''#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
#define BB430_BLUE 1
#define BB40_ORANGE 2
#define BB_DIM 3
#define BB_CYAN 4
#define BB_WHITE 5
#define BB_RED 6
#define BB430_DARK 7
#define BB_GREEN 8
#define BB_YELLOW 9
static uint8_t bb74_layer=BB74_DUCK,bb74_repeat_div=0,bb74_duck_source=0,bb74_delay_mode=0;
static uint8_t bb74_feedback,bb74_crush_character,bb74_master_comp,bb74_duck_attack,bb74_duck_release;
static uint8_t bb53_level[5],bb53_mute[5],bb65_level,bb65_muted;
static int8_t bb74_filter[6];
static uint8_t bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6];
static const uint8_t BB432_DRUM_KEY_TO_PAD[16]={7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15};
static const char *const bb52_pad_labels[16]={"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK","K SUB","S THICK","CHH LOFI","BONGO","CRASH","RIDE","TRI","THUMBS"};
static int saw_kick,saw_snare,saw_thumbs,saw_p,saw_01,saw_02,saw_16;
static void bb903_rect(uint16_t* p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t color){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)color;}
static void bb903_text(uint16_t* p,uint32_t sy,int32_t x,int32_t y,const char* t,uint16_t color,uint8_t scale){(void)p;(void)sy;(void)x;(void)y;(void)color;(void)scale;
 if(!strcmp(t,"KICK"))saw_kick=1;
 if(!strcmp(t,"SNARE"))saw_snare=1;
 if(!strcmp(t,"THUMBS"))saw_thumbs=1;
 if(!strcmp(t,"P"))saw_p=1;
 if(!strcmp(t,"01"))saw_01=1;
 if(!strcmp(t,"02"))saw_02=1;
 if(!strcmp(t,"16"))saw_16=1;
}
static void bb40_num3(char out[4],uint32_t n){snprintf(out,4,"%03u",n%1000u);}
static void bb682_number2(char out[3],uint32_t n){snprintf(out,3,"%02u",n%100u);}
''' + render + r'''
int main(void){uint16_t px[1]={0};
 bb430_render_mixer(px,0);assert(saw_kick&&saw_p&&saw_01);
 bb74_duck_source=1;bb430_render_mixer(px,0);assert(saw_snare&&saw_02);
 bb74_duck_source=15;bb74_repeat_div=4;bb430_render_mixer(px,0);assert(saw_thumbs&&saw_16);
 return 0;}
'''
        native(source)
    def test_07_launch_passes_all_references(self):
        p=ROOT/'scripts/build-beta741-duck-source-macos.sh'
        result=subprocess.run(['bash','-n',str(p)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn(' --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"',p.read_text())
    def test_08_companion_pin_and_no_project_change(self):
        self.assertEqual(self.new.count('BB71_MAX_RECORD_BYTES'),self.old.count('BB71_MAX_RECORD_BYTES'))
        self.assertEqual(self.new.count('#include "bb72_project_sync.c"'),1)
        self.assertNotIn('FM-1_756',self.new) # source identity set safely by builder

if __name__=='__main__':unittest.main()
