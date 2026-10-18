"""Source pinned Beta8.1 visible-strip checks and native compiled pixel comparisons."""
from __future__ import annotations
import hashlib,importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'hardware/ac791n/tools/beta81_display_controls.py'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm766_source.c'
spec=importlib.util.spec_from_file_location('bb81opt',CONTROL)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def func(src,name):
    pattern=r'static[^\n]*\b'+re.escape(name)+r'\s*\([^;]*?\)\s*\n\{\{?'
    m=re.search(pattern,src)
    if not m:raise AssertionError('function not found: '+name)
    j=m.end();depth=2 if src[j-2:j]=='{{' else 1
    while depth:
        if src[j]=='{':depth+=1
        elif src[j]=='}':depth-=1
        j+=1
    return src[m.start():j]

def run_native(body):
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'render.c';ex=Path(tmp)/'render'
        p.write_text(body)
        cc=subprocess.run(['cc','-std=c99','-O2','-Wall','-Wextra','-Wno-unused-parameter',str(p),'-o',str(ex)],text=True,capture_output=True)
        if cc.returncode:raise AssertionError('native compile failed: '+cc.stderr[:7000])
        res=subprocess.run([str(ex)],text=True,capture_output=True)
        if res.returncode:raise AssertionError('native execution failed: '+res.stderr+' '+res.stdout)
        return res.stdout.strip()

class TestBeta81(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.old=BASE.read_text();cls.new=mod.patch(cls.old)
    def test_pin(self):
        self.assertEqual(mod.sha(self.old),mod.PARENT_SHA)
        self.assertEqual(mod.sha(self.new),mod.TARGET_SHA)
    def test_reverse(self):self.assertEqual(mod.shadow(self.new),self.old)
    def test_only_four_anchored_changes(self):
        self.assertEqual(len(mod.PAIRS),4)
        for a,b in mod.PAIRS:self.assertEqual(self.old.count(a),1);self.assertEqual(self.new.count(b),1)
    def test_reject_unpinned(self):
        with self.assertRaises(ValueError):mod.patch(self.old+'\n')
        with self.assertRaises(ValueError):mod.shadow(self.new+'\n')
    def test_protected_audio_and_display(self):
        for name in ('bb903_rect','bb903_text','bb903_render_strip','bb903_ui_service','bb903_lcd_ready','bb430_seq_service','bb430_render_seq','bb65_render_seq'):
            self.assertEqual(func(self.old,name),func(self.new,name),name)
        self.assertIn('lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H',self.new)
    def test_wave_geometry_exhaustive(self):
        n=0
        for sy in range(0,240,24):
            visible=not(sy+24<=48 or sy>=48+88)
            for y in range(48,136):
                if sy<=y<sy+24:self.assertTrue(visible)
            n+=int(visible)
        self.assertEqual(n,4)
    def test_drum_geometry_exhaustive(self):
        old=0;new=0
        for sy in range(0,240,24):
            for i in range(16):
                y=48+(i%8)*18;visible=not(y+7<=sy or y>=sy+24)
                old+=1;new+=int(visible)
                for yy in range(y,y+7):
                    if sy<=yy<sy+24:self.assertTrue(visible)
        print('DRUM labels examined across 10 strips:',old,'=>',new)
        self.assertLess(new,old//2)
    def test_mixer_regions_exhaustive(self):
        total_bar=0;total_label=0
        for sy in range(0,240,24):
            name=not(sy+24<=51 or sy>=58)
            bar=not(sy+24<=74 or sy>=182)
            value=not(sy+24<=190 or sy>=197)
            col=not(sy+24<=51 or sy>=197)
            for y in list(range(51,58))+list(range(74,182))+list(range(190,197)):
                if sy<=y<sy+24:self.assertTrue(col)
            for y in range(74,182):
                if sy<=y<sy+24:self.assertTrue(bar)
            total_bar+=int(bar);total_label+=int(value)
        print('Mixer fader computations per display:',10*6,'=>',total_bar*6)
        self.assertLess(total_bar,8)
        self.assertLess(total_label,3)
    def test_parent_chain_and_memory_guards(self):
        b=(ROOT/'hardware/ac791n/tools/build_beta81_display.py').read_text()
        for needle in ("TARGET='FM-1_767'","src767=opt81.patch(src766)","full=opt81.shadow(full)","parent.main()","src766!=PIN_766.read_text()","PIN_766,opt81.PARENT_SHA","saved={p:p.read_bytes() if p.is_file() else None for p in inherited}","parent.TARGET=TARGET"):
            self.assertIn(needle,b)
        for bad in ('MIN_FREE_APP=','MAX_RAM_DATA=','MAX_RAM_FAST='):
            self.assertNotIn(bad,b)
    def test_parent_output_contract_excludes_nonexistent_globals(self):
        # The actual build_beta721_musical_sync module exposes regen,
        # sync.shadow_for_inherited, TARGET and main -- no file path globals.
        b=(ROOT/'hardware/ac791n/tools/build_beta81_display.py').read_text()
        for bad in ('parent.CANDIDATE','parent.BUNDLE','parent.REPORT',
                    'parent.PREFLIGHT','old_parent_outputs','getattr(parent,key)'):
            self.assertNotIn(bad,b)
        for expected in ('old_regen=parent.regen',
                         'old_shadow=parent.sync.shadow_for_inherited',
                         'old_target=parent.TARGET',
                         'parent.regen=old_regen',
                         'parent.sync.shadow_for_inherited=old_shadow',
                         'parent.TARGET=old_target'):
            self.assertIn(expected,b)
    def test_wrapper_reaches_inherited_builder_and_restores_context(self):
        # Import the actual entrypoint with a parent that has *only* the
        # exported API. This catches the precise AttributeError observed on Mac.
        import types, sys, unittest.mock
        tool=ROOT/'hardware/ac791n/tools/build_beta81_display.py'
        names=['build_beta721_musical_sync','beta73_workflow_controls',
          'beta731_drum_step_controls','beta74_fx_ui_controls',
          'beta741_duck_source_controls','beta75_filter_lfo_controls',
          'beta751_bass_lfo_dezip_controls','beta76_crusher_insert_controls',
          'beta761_crush_level_controls','beta762_navigation_gate_controls',
          'beta77_delay_controls','beta78_beat_repeat_controls',
          'beta79b_bass_gate_controls','beta80_display_controls',
          'beta81_display_controls']
        mockmods={name:types.ModuleType(name) for name in names}
        for name,modfake in mockmods.items():
            if name!='build_beta721_musical_sync':modfake.PARENT_SHA='match'
        parent=mockmods['build_beta721_musical_sync']
        def old_regen():pass
        def old_shadow(s):return s
        parent.regen=old_regen
        parent.sync=types.SimpleNamespace(shadow_for_inherited=old_shadow)
        parent.TARGET='FM-1_752'
        class ReachedParent(Exception):pass
        visits=[]
        def call_parent():
            visits.append((parent.TARGET,parent.regen is old_regen,
                           parent.sync.shadow_for_inherited is old_shadow))
            raise ReachedParent()
        parent.main=call_parent
        with unittest.mock.patch.dict(sys.modules,mockmods):
            spec=importlib.util.spec_from_file_location('bb81_actual_builder_test',tool)
            candidate=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(candidate)
            with tempfile.TemporaryDirectory() as d:
                temp=Path(d);(temp/'hardware/ac791n/build').mkdir(parents=True)
                seed=temp/'seed.c';seed.write_bytes(b'known pinned source')
                candidate.ROOT=temp
                candidate.BUILD=temp/'hardware/ac791n/build'
                candidate.sha=lambda data:'match'
                for name in dir(candidate):
                    if name.startswith('PIN_'):setattr(candidate,name,seed)
                protected=candidate.BUILD/'Beta721_MusicalSync_Preflight.txt'
                protected.write_bytes(b'preserved')
                with self.assertRaises(ReachedParent):candidate.main()
                self.assertEqual(protected.read_bytes(),b'preserved')
        self.assertEqual(visits,[("FM-1_767",False,False)])
        self.assertIs(parent.regen,old_regen)
        self.assertIs(parent.sync.shadow_for_inherited,old_shadow)
        self.assertEqual(parent.TARGET,'FM-1_752')
    def test_no_dsp_or_lcd_driver_edits(self):
        edits=''.join(after for _,after in mod.PAIRS)
        for forbidden in ('lcd_blit(','bb_audio_service(','bb_fm_render(','fl_write(','flash_erase('):
            self.assertNotIn(forbidden,edits)
    def test_native_pixel_exact_wave_drum_mixer(self):
        # Execute the actual old and new renderer bodies, not recreated algorithms.
        names=['bb903_render_wave','bb430_render_drum','bb430_render_mixer']
        pairs=[]
        for name in names:
            a=func(self.old,name).replace(name+'(',name+'_old(',1).replace('{{','{').replace('}}','}')
            b=func(self.new,name).replace(name+'(',name+'_new(',1).replace('{{','{').replace('}}','}')
            pairs.append((a,b))
        # C harness imitates only drawing primitives/formatting; all three screen
        # renderer functions are compiled exactly from the candidate firmware.
        prologue=r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define BB903_STRIP_H 24u
#define BB40_VIEW_W 216u
#define BB40_VIEW_X 12u
#define BB40_WAVE_TOP 48u
#define BB40_WAVE_H 88u
#define BB40_STAGE_CHOP 1u
#define BB40_MODE_MAN 3u
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
#define BB_BLACK 1u
#define BB_DIM 2u
#define BB_GREEN 3u
#define BB_CYAN 4u
#define BB40_ORANGE 5u
#define BB_YELLOW 6u
#define BB_WHITE 7u
#define BB_RED 8u
#define BB430_GOLD 9u
#define BB430_DARK 10u
#define BB430_BLUE 11u
static uint16_t bb40_wave_peak[BB40_VIEW_W];
static uint32_t bb40_active_slices=3,bb40_slice_start[24]={12,400,1000},bb40_slice_end[24]={17,440,1300};
static uint32_t bb40_selected_slice=1,bb40_master_start=3,bb40_master_end=1900;
static uint32_t bb40_edit_stage=BB40_STAGE_CHOP,bb40_chop_mode=BB40_MODE_MAN,bb40_manual_started=1;
static struct {uint32_t active;uint64_t phase_q16;} bb40_preview={1,600ull<<16};
static void bb40_view_range(uint32_t*a,uint32_t*b){*a=0;*b=2048;}
static uint32_t bb903_frame_x(uint32_t frame,uint32_t a,uint32_t b){
    uint32_t span=b-a;
    if (!span || frame<a || frame>b)return 0xFFFFFFFFu;
    if (frame==b)return BB40_VIEW_X+BB40_VIEW_W-1u;
    return BB40_VIEW_X+((frame-a)*BB40_VIEW_W)/span;
}
static uint8_t BB432_DRUM_KEY_TO_PAD[16]={0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15};
static uint8_t bb52_mute[16];static uint32_t bb52_selected_pad=4;
static uint8_t bb74_layer,bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6],bb74_feedback=65,bb74_delay_mode=2,bb74_crush_character=30;
static int8_t bb74_filter[6];
static uint8_t bb74_master_comp=15,bb74_duck_attack=50,bb74_duck_release=120,bb74_duck_source=5,bb74_repeat_div=2;
static uint8_t bb53_level[6]={50,70,90,25,80,40},bb53_mute[6],bb65_level=25,bb65_muted=0,bb77_clamped=0;
static const char* bb52_pad_labels[16]={"KICK 1","SNARE 1","CHH 1","OHH","CONGA","CLAP","SHAKER","RIM","KICK 2","SNARE 2","CHH 2","BONGO","CRASH","RIDE","TRIANGLE","THUMBS"};
static void bb40_num3(char *s,uint32_t n){s[0]=(char)('0'+(n/100u)%10u);s[1]=(char)('0'+(n/10u)%10u);s[2]=(char)('0'+n%10u);s[3]=0;}
static void bb682_number2(char *s,uint32_t n){s[0]=(char)('0'+(n/10u)%10u);s[1]=(char)('0'+n%10u);s[2]=0;}
static uint32_t rect_calls,text_calls;
static void bb903_rect(uint16_t*px,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t colour){
    rect_calls++;
    int32_t x0=x,x1=x+w,y0=y,y1=y+h;
    if(x0<0)x0=0;if(x1>240)x1=240;
    if(y0<(int32_t)sy)y0=(int32_t)sy;
    if(y1>(int32_t)(sy+24))y1=(int32_t)(sy+24);
    for(int32_t yy=y0;yy<y1;yy++)for(int32_t xx=x0;xx<x1;xx++)px[(yy-sy)*240+xx]=colour;
}
static void bb903_text(uint16_t*px,uint32_t sy,int32_t x,int32_t y,const char*t,uint16_t colour,uint32_t scale){
    text_calls++;
    if(y+(int32_t)(7*scale)<=(int32_t)sy || y>=(int32_t)(sy+24))return;
    while(*t){
        if(*t!=' ')bb903_rect(px,sy,x,y,5*(int32_t)scale,7*(int32_t)scale,colour);
        x+=(int32_t)(6*scale);t++;
    }
}
'''
        body=prologue+'\n'+'\n'.join(a+'\n'+b for a,b in pairs)+r'''
int main(void){
    static uint16_t a[240*24],b[240*24];
    uint64_t ow=0,nw=0,od=0,nd=0,om=0,nm=0;
    for(int i=0;i<BB40_VIEW_W;i++)bb40_wave_peak[i]=(uint16_t)(1300u+((unsigned)i*137u)%30000u);
    for(unsigned stage=0;stage<=1;stage++)for(unsigned strip=0;strip<10;strip++){
        uint32_t sy=strip*24u;
        bb40_edit_stage=stage;
        memset(a,0,sizeof(a));memset(b,0,sizeof(b));
        rect_calls=text_calls=0;bb903_render_wave_old(a,sy);ow+=rect_calls;
        rect_calls=text_calls=0;bb903_render_wave_new(b,sy);nw+=rect_calls;
        if(memcmp(a,b,sizeof(a))){fprintf(stderr,"wave mismatch: stage %u strip %u\n",stage,strip);return 2;}
    }
    for(unsigned selected=0;selected<4;selected++)for(unsigned strip=0;strip<10;strip++){
        uint32_t sy=strip*24u;
        bb52_selected_pad=selected;bb52_mute[selected]=(uint8_t)(selected&1u);
        memset(a,0,sizeof(a));memset(b,0,sizeof(b));
        rect_calls=text_calls=0;bb430_render_drum_old(a,sy);od+=text_calls;
        rect_calls=text_calls=0;bb430_render_drum_new(b,sy);nd+=text_calls;
        if(memcmp(a,b,sizeof(a))){fprintf(stderr,"drum mismatch: pad %u strip %u\n",selected,strip);return 3;}
    }
    for(unsigned mode=0;mode<=6;mode++)for(unsigned strip=0;strip<10;strip++){
        uint32_t sy=strip*24u;bb74_layer=(uint8_t)mode;
        bb53_mute[1]=(uint8_t)(strip&1u);bb65_muted=(uint8_t)(strip&1u);
        for(unsigned c=0;c<6;c++){bb74_filter[c]=(int8_t)(-100+(int)c*37);bb74_comp[c]=(uint8_t)(12+c*16);bb74_duck[c]=(uint8_t)(c*10);bb74_delay[c]=(uint8_t)(c*9);bb74_crush[c]=(uint8_t)(c*13);}
        memset(a,0,sizeof(a));memset(b,0,sizeof(b));
        rect_calls=text_calls=0;bb430_render_mixer_old(a,sy);om+=rect_calls+text_calls;
        rect_calls=text_calls=0;bb430_render_mixer_new(b,sy);nm+=rect_calls+text_calls;
        if(memcmp(a,b,sizeof(a))){fprintf(stderr,"mixer mismatch: mode %u strip %u\n",mode,strip);return 4;}
    }
    if(!(nw<ow && nd<od && nm<om)){
       fprintf(stderr,"insufficient culling: wave %llu/%llu drums %llu/%llu mixer %llu/%llu\n",(unsigned long long)nw,(unsigned long long)ow,(unsigned long long)nd,(unsigned long long)od,(unsigned long long)nm,(unsigned long long)om);return 5;
    }
    printf("pixel-exact renderers: WAVE rects %llu->%llu DRUM text %llu->%llu MIXER work %llu->%llu\n",(unsigned long long)ow,(unsigned long long)nw,(unsigned long long)od,(unsigned long long)nd,(unsigned long long)om,(unsigned long long)nm);
    return 0;
}
'''
        print(run_native(body))

if __name__=='__main__':unittest.main()
