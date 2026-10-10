'''Native bassline preset and note-sustain regression tests for Beta 6.5.
This checks actual generated C literals plus the Mac builder's source contracts.
It is NOT a substitute for firmware JieLi compilation or hearing the device.
'''
import ast,unittest,shutil,subprocess,tempfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CHILD=ROOT/'hardware/ac791n/tools/build_beta65.py'
PARENT=ROOT/'hardware/ac791n/tools/build_beta643.py'

def lit(path,name):
 for n in ast.parse(path.read_text()).body:
  if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in n.targets):
   return ast.literal_eval(n.value)
 raise AssertionError('missing '+name)

def swap_func(src,signature,new):
 start=src.index(signature);j=src.index('{',start);depth=0
 for p in range(j,len(src)):
  if src[p]=='{':depth+=1
  elif src[p]=='}':
   depth-=1
   if depth==0:return src[:start]+new+src[p+1:]
 raise AssertionError('unterminated '+signature)

def patched_c():
 state=lit(PARENT,'BASS_STATE')
 state=state.replace('static volatile uint16_t bb65_diag_peak;',
  'static volatile uint16_t bb65_diag_peak;\nstatic uint16_t bb65_diag_live_window,bb65_diag_live,bb65_diag_shown_live;\nstatic uint8_t bb65_diag_shown_held;')
 state=state.replace('static uint8_t bb65_boost=2u;','static uint8_t bb65_boost=1u;')
 state=state.replace('"808 SUB","BOOM BAP","RUBBER","REESE","ACID BITE","TEST C4"',
  '"ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"')
 h=lit(PARENT,'BASS_HELPERS')
 h=swap_func(h,'static void bb65_patch(uint8_t patch[155])',lit(CHILD,'BASSLINE_PATCH').strip())
 h=swap_func(h,'static void bb65_note_on(uint32_t physical)',lit(CHILD,'BASSLINE_NOTE').strip())
 h=swap_func(h,'static void bb65_diag_refresh(uint32_t now)',lit(CHILD,'BASSLINE_DIAG').strip())
 h=h.replace('bb65_diag_peak=0u;bb65_diag_shown_peak=0u;',
   'bb65_diag_peak=0u;bb65_diag_shown_peak=0u;\n'
   '    bb65_diag_live_window=0u;bb65_diag_live=0u;\n'
   '    bb65_diag_shown_live=0u;bb65_diag_shown_held=0u;')
 return state+'\n'+h

STUB=r'''#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB_MSFA_N 64u
#define FM1_TICKS_PER_US 1u
static uint32_t bb430_seq_running,bb440_transport_tick,dirty;
static uint16_t bb430_bpm=90;
static uint8_t bb430_page;
typedef struct {uint8_t key, held;} bb_msfa_voice_t;
static uint32_t note_on_count,off_count,last_note;
static uint8_t last_patch[155];
static void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *p,uint8_t n,uint8_t vel){(void)vel;v->key=n;v->held=1u;last_note=n;note_on_count++;memcpy(last_patch,p,155u);}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->held=0u;off_count++;}
static uint32_t fm1_ticks(void){return 0u;}
static void bb430_mark_page(void){dirty++;}
'''

def run_c(text):
 cc=shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
 if not cc:raise unittest.SkipTest('native C11 compiler missing')
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'bass.c';exe=Path(d)/'bass';p.write_text(text)
  c=subprocess.run([cc,'-std=c11','-O0','-Wall','-Wextra','-Werror','-Wno-unused-variable','-Wno-unused-function',str(p),'-o',str(exe)],capture_output=True,text=True)
  if c.returncode:raise AssertionError(c.stderr)
  e=subprocess.run([str(exe)],capture_output=True,text=True)
  if e.returncode:raise AssertionError('native C test failed: '+str(e.returncode)+'\n'+e.stdout+'\n'+e.stderr)

class MusicalBassTests(unittest.TestCase):
 def test_presets_exactly_six_distinct_with_held_fundamental_and_release(self):
  run_c(STUB+patched_c()+r'''
int main(void){
 uint8_t first[155],p[155];uint32_t distinct=0;
 bb65_init();
 for(uint32_t preset=0;preset<6u;preset++){
  bb65_preset=(uint8_t)preset;
  bb65_patch(p);
  assert(p[5u*21u+16u]>=90u); /* loud fundamental carrier */
  assert(p[5u*21u+6u]>=90u);  /* sustain LEVEL 3 */
  assert(p[5u*21u+7u]==0u);  /* eventual release */
  assert(p[5u*21u+18u]==1u); /* ratio-one fundamental */
  assert(p[5u*21u+17u]==0u); /* oscillator ratio mode */
  assert(p[134]==(preset==2u||preset==4u||preset==5u?30u:31u));
  assert(p[135]==0u);
  for(uint32_t op=0;op<6u;op++){
   uint32_t q=op*21u;
   assert(p[q+16u]<=99u && p[q+18u]<=31u);
   for(uint32_t e=0;e<4u;e++)assert(p[q+e]<=99u&&p[q+4u+e]<=99u);
  }
  if(preset==0u)memcpy(first,p,155);
  else if(memcmp(first,p,155))distinct++;
 }
 assert(distinct==5u);
 return 0;
}''')
 def test_hold_key_stays_on_until_released_and_range_is_c2_d4(self):
  run_c(STUB+patched_c()+r'''
int main(void){
 bb65_init();bb430_page=BB65_PAGE_BASS;
 bb65_input(1u<<7);assert(note_on_count==1u && last_note==43u);
 for(uint32_t i=0;i<500u;i++)bb65_input(1u<<7);
 assert(off_count==0u&&bb65_voice.held==1u&&bb65_held==(1u<<7));
 bb65_input(0u);assert(off_count==1u && bb65_active_note==255u);
 for(uint32_t i=0;i<100u;i++)bb65_input(0u);
 assert(off_count==1u);
 bb65_input(1u<<0);assert(last_note==36u);
 bb65_input(0u);
 bb65_preset=5u;bb65_note_on(26u);assert(last_note==62u && bb65_voice.held==1u);
 bb65_stop_note();assert(off_count==3u);
 return 0;
}''')
 def test_sus_window_is_recent_not_lifetime_peak(self):
  run_c(STUB+patched_c()+r'''
int main(void){
 bb65_init();bb430_page=BB65_PAGE_BASS;bb65_held=(1u<<5);
 bb65_diag_peak=512u;bb65_diag_live_window=212u;
 bb65_diag_refresh(400000u);
 assert(bb65_diag_live==212u && bb65_diag_peak==512u);
 assert(bb65_diag_live_window==0u && bb65_diag_shown_held==1u);
 bb65_diag_refresh(800000u);
 assert(bb65_diag_live==0u && bb65_diag_peak==512u);
 bb65_held=0u;bb65_diag_refresh(1200000u);
 assert(bb65_diag_shown_held==0u&&dirty>=3u);
 return 0;
}''')
 def test_builder_preserves_sequencer_mixer_and_boot_contracts(self):
  s=CHILD.read_text()
  for x in ('b643.validate_source(src)','originals={s:func(src,s) for s in protected}',
   'func(src,s)!=old','b643.b.SAMPLE_MIX','b643.b.b63.AUDIO_SERVICE',
   'b643.b.b63.b591.require_current_lcd_guard(src)',
   "PRODUCT='FM-1_975'",'BB65_SUSTAIN_MARKER',
   'bb65_diag_live_window=(uint16_t)amp','bb65_diag_live=recent;',
   'BASS MUSICAL SUSTAIN 975',"b'FM-1_974'", "b'FM-1_975'",
   'BASSLINE_PATCH', 'BASSLINE_NOTE'):
   self.assertIn(x,s,x)
  self.assertIn("FM_RENDER=b643.FM_RENDER",s)
  self.assertIn('build_beta65.py',(ROOT/'scripts/build-hardware-beta65-macos.sh').read_text())
 def test_real_builder_import_when_checkout_complete(self):
  tools=CHILD.parent
  if not (tools/'build_beta01.py').exists() or not (tools/'build_beta55.py').exists():
   self.skipTest('requires full Mac builder checkout')
  py=("import importlib.util,sys;from pathlib import Path;"
      "p=Path('hardware/ac791n/tools').resolve();sys.path.insert(0,str(p));"
      "s=importlib.util.spec_from_file_location('sustain',p/'build_beta65.py');"
      "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
      "assert m.PRODUCT=='FM-1_975';assert m.BASSLINE_NOTE.count('36u+physical')==1")
  proc=subprocess.run(['python3','-c',py],cwd=ROOT,capture_output=True,text=True,timeout=120)
  self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)
if __name__=='__main__':unittest.main()

class SourceAnchors(unittest.TestCase):
 def test_every_overlay_anchor_on_real_beta643_literals(self):
  state=lit(PARENT,'BASS_STATE');helpers=lit(PARENT,'BASS_HELPERS');ui=lit(PARENT,'BASS_UI')
  checks=((state,'static volatile uint16_t bb65_diag_peak;'),
          (state,' "808 SUB","BOOM BAP","RUBBER","REESE","ACID BITE","TEST C4"'),
          (state,'static uint8_t bb65_boost=2u;'),
          (helpers,'bb65_diag_peak=0u;bb65_diag_shown_peak=0u;'),
          (ui,'char bpm[4],lev[4],gate[4],key[4],events[4],peak[4];'),
          (ui,'bb40_num3(peak,(uint32_t)bb65_diag_peak);'),
          (ui,'    bb903_text(px,sy,8,221,"K",BB_DIM,1);'))
  for src,anchor in checks:self.assertEqual(src.count(anchor),1,anchor)
  for sig in ('static void bb65_patch(uint8_t patch[155])',
              'static void bb65_note_on(uint32_t physical)',
              'static void bb65_diag_refresh(uint32_t now)'):
   self.assertEqual(helpers.count(sig),1,sig)
  builder=PARENT.read_text()
  self.assertIn("prior='if(amp>(uint32_t)bb65_diag_peak)bb65_diag_peak=(uint16_t)amp;'",CHILD.read_text())
  self.assertIn('if(amp>(uint32_t)bb65_diag_peak)bb65_diag_peak=(uint16_t)amp;',builder)
  self.assertIn('            s=bb_sample_mix_one(s);',builder)
  self.assertIn("'static void bb64_input_scan(void)'",builder)
 def test_bass_screen_text_compiles_as_real_c(self):
  ui=lit(PARENT,'BASS_UI')
  start=ui.index('static void bb65_render(uint16_t *px,uint32_t sy)')
  brace=ui.index('{',start);depth=0;end=None
  for k in range(brace,len(ui)):
   if ui[k]=='{':depth+=1
   elif ui[k]=='}':
    depth-=1
    if depth==0:end=k+1;break
  self.assertIsNotNone(end)
  u=ui[start:end].replace('char bpm[4],lev[4],gate[4],key[4],events[4],peak[4];',
      'char bpm[4],lev[4],gate[4],key[4],events[4],peak[4],sus[4];')
  u=u.replace('bb40_num3(peak,(uint32_t)bb65_diag_peak);',
    'bb40_num3(peak,(uint32_t)bb65_diag_peak);\n    bb40_num3(sus,(uint32_t)bb65_diag_live);')
  u=u.replace('    bb903_text(px,sy,8,221,"K",BB_DIM,1);',
    '''    bb903_text(px,sy,8,207,"HELD",BB_DIM,1);
    bb903_text(px,sy,40,207,bb65_held?"YES":"NO",bb65_held?BB_GREEN:BB_RED,1);
    bb903_text(px,sy,106,207,"SUS",BB_DIM,1);
    bb903_text(px,sy,139,207,sus,bb65_diag_live?BB_GREEN:BB_RED,1);
    bb903_text(px,sy,8,221,"K",BB_DIM,1);''')
  stub=STUB+patched_c()+'''
#define BB_GREEN 1u
#define BB_WHITE 1u
#define BB_RED 1u
#define BB_CYAN 1u
#define BB_DIM 1u
static void bb40_num3(char *s,uint32_t x){s[0]=(char)('0'+x%10);s[1]=0;}
static void bb903_text(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *t,uint16_t c,uint32_t scale){(void)p;(void)sy;(void)x;(void)y;(void)t;(void)c;(void)scale;}
static void bb903_rect(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t c){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)c;}
'''+u+'''
int main(void){uint16_t px[240]={0};bb65_init();bb65_render(px,0);return 0;}
'''
  run_c(stub)
