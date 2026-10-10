"""Beta 6.1B source-safety + executable actual C chord/resize tests.
This does NOT replace compiler/resource/integration checks on the user's Mac.
"""
from __future__ import annotations
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/build_beta61b.py'
BASE=ROOT/'hardware/ac791n/tools/build_beta61a.py'
WRAPPER=ROOT/'scripts/build-hardware-beta61b-macos.sh'

def grab(file,keys):
    tree=ast.parse(file.read_text());out={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            k=node.targets[0].id
            if k in keys and isinstance(node.value,(ast.Constant,ast.JoinedStr)):
                out[k]=ast.literal_eval(node.value)
    return out

def compile_c(code):
    cc=shutil.which('cc') or shutil.which('clang')
    if cc is None:raise unittest.SkipTest('no C compiler available')
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'test.c';exe=Path(td)/'test';path.write_text(code)
        p=subprocess.run([cc,'-std=c11','-O1','-Wall','-Werror',
                          '-Wno-unused-variable','-Wno-unused-function',str(path),'-o',str(exe)],
                         capture_output=True,text=True)
        if p.returncode:raise AssertionError(p.stderr)
        p=subprocess.run([str(exe)],capture_output=True,text=True)
        if p.returncode:raise AssertionError(p.stderr+f' exit {p.returncode}')

class ExtendedMidiAndDrumResize(unittest.TestCase):
    def test_scope_built_on_verified_beta61a(self):
        s=SCRIPT.read_text();base=BASE.read_text()
        self.assertIn("P61=HERE/'build_beta61a.py'",s)
        self.assertIn('b61.validate_source(src)',s)
        self.assertIn('for sig,old in protected.items():',s)
        self.assertIn('b591.require_current_lcd_guard(src)',s)
        self.assertIn('base.base.patch_stock_fwsc(raw,app,PRODUCT)',s)
        self.assertIn("b'FM-1_966' in app",s)
        self.assertIn("b'FM-1_967'",s)
        self.assertIn('FM1_BBoy_Hardware_Beta61B.fwsc',s)
        self.assertIn('EXT FM PITCH LIVE DR RESIZE 967',s)
        self.assertIn('DRUM TOOLS: during PLAY',s)
        self.assertIn('bb62_seq_midi[i][step]',s)
        self.assertIn('bb62_print_undo_midi',s)
        self.assertTrue(WRAPPER.exists())
        self.assertIn('build_beta61b.py',WRAPPER.read_text())
        self.assertIn('FM-1_966',base)

    def test_native_C_extended_six_note_chords_actual_helper(self):
        ext=grab(SCRIPT,{'STATE','EXPAND'});base=grab(BASE,{'STATE'})
        self.assertEqual(set(ext),{'STATE','EXPAND'})
        self.assertIn('bb62_virtual_midi',ext['STATE'])
        self.assertIn('bb62_retrigger|=1u<<id;',ext['EXPAND'])
        original=base['STATE']
        needle='static uint8_t bb61_note_on_pitch(uint32_t k)'
        original=original.replace(needle,ext['STATE']+'\n'+needle)
        original=original.replace('    midi=53+(int32_t)k+12*octave;',
                '''    midi=53+(int32_t)k+12*octave;
    if((bb49_mode==2u || bb49_mode==3u) && bb49_physical &&
       (bb62_virtual_mask&(1u<<k)))midi=(int32_t)bb62_virtual_midi[k];
    else if((bb48_seq_mask&(1u<<k)) && bb62_seq_active_midi[k])
       midi=(int32_t)bb62_seq_active_midi[k];''')
        code=r'''#include <stdint.h>
#include <string.h>
#include <assert.h>
#define BB60_SEQ_VOICES 6u
#define BB49_MASK 0x07FFFFFFu
#define BB430_SEQ_STEPS 64u
static uint8_t bb49_chord,bb49_user_count;
static int8_t bb49_user_intervals[6];
static uint32_t bb49_physical;
'''+original+'\n'+ext['EXPAND']+r'''
static uint32_t pop(uint32_t x){uint32_t n=0;while(x){n+=(x&1u);x>>=1;}return n;}
static uint8_t midi_at(uint32_t mask,uint32_t at){
  uint32_t k,n=0;for(k=0;k<27;k++)if(mask&(1u<<k)){
    if(n++==at)return bb62_virtual_midi[k];
  }return 0u;
}
int main(void){
  uint32_t p,m,k,cnt;
  bb49_chord=1u;bb49_mode=2u;bb61_live_octave=0;
  p=(1u<<24u);bb49_physical=p;m=bb62_expand_chord(p);
  assert(pop(m)==3u);
  cnt=0u;for(k=0;k<27;k++)if(m&(1u<<k)){
      uint8_t v=bb62_virtual_midi[k];
      assert(v==77u||v==81u||v==84u);cnt++;
      assert(bb61_note_on_pitch(k)==v);
  }
  assert(cnt==3u);
  bb49_chord=1u;p=(1u<<26u);bb49_physical=p;
  m=bb62_expand_chord(p);assert(pop(m)==3u);
  for(k=0;k<27;k++)if(m&(1u<<k)){
    uint8_t v=bb62_virtual_midi[k];assert(v==79u||v==83u||v==86u);
  }
  bb49_chord=9u;bb49_user_count=6u;
  {int8_t a[6]={0,3,7,10,14,17};memcpy(bb49_user_intervals,a,6);}
  m=bb62_expand_chord(p);assert(pop(m)==6u);
  for(k=0;k<27;k++)if(m&(1u<<k)){
    uint8_t v=bb62_virtual_midi[k];assert(v==79u||v==82u||v==86u||v==89u||v==93u||v==96u);
  }
  bb61_live_octave=2;bb49_chord=1u;
  m=bb62_expand_chord(p);assert(pop(m)==3u);
  for(k=0;k<27;k++)if(m&(1u<<k)){
      uint8_t v=bb62_virtual_midi[k];assert(v==103u||v==107u||v==110u);
  }
  bb62_seq_active_midi[7]=114u;bb48_seq_mask=1u<<7u;bb49_physical=0u;
  assert(bb61_note_on_pitch(7u)==114u);
  bb61_live_octave=-2;assert(bb61_note_on_pitch(7u)==114u);
  bb48_seq_mask=0u;assert(bb61_note_on_pitch(7u)==36u);
  return 0;
}'''
        compile_c(code)

    def test_native_C_deferred_drum_bar_boundary(self):
        state=grab(SCRIPT,{'STATE','RESIZE'});self.assertIn('RESIZE',state)
        code=r'''#include <stdint.h>
#include <assert.h>
#define BB440_TOOL_HALF 0u
#define BB440_TOOL_DOUBLE 1u
#define BB52_TICKS_BAR 384u
static uint8_t bb430_seq_running=1u,bb440_countin_active;
static uint8_t bb62_resize_pending;
static uint8_t bb52_bars=1u;
static uint8_t count[8]={2u,0u,0u,0u,0u,0u,0u,0u};
static uint16_t hits[8][128]={{0u,168u}};
static uint32_t undo_count;
static void bb52_half_double(uint32_t tool){
    uint32_t p,i,period=(uint32_t)bb52_bars*384u;
    ++undo_count;
    if(tool==BB440_TOOL_HALF){
        if(bb52_bars<2u || (bb52_bars&1u))return;
        bb52_bars/=2u;
        for(p=0;p<8;p++){
            uint32_t j=0;
            for(i=0;i<count[p];i++)if(hits[p][i]<(uint32_t)bb52_bars*384u)hits[p][j++]=hits[p][i];
            count[p]=(uint8_t)j;
        }
    }else{
        if(bb52_bars>2u)return;
        for(p=0;p<8;p++)if(count[p]>64u)return;
        for(p=0;p<8;p++){
            uint32_t n=count[p];for(i=0;i<n;i++)hits[p][n+i]=hits[p][i]+period;
            count[p]=(uint8_t)(n*2u);
        }
        bb52_bars*=2u;
    }
}
'''+state['RESIZE']+r'''
int main(void){
  uint32_t tick;
  bb62_resize_pending=2u;
  for(tick=1u;tick<384u;tick++)bb62_apply_drum_resize(tick);
  assert(bb52_bars==1u && count[0]==2u && undo_count==0u);
  bb62_apply_drum_resize(384u);
  assert(bb52_bars==2u && count[0]==4u);
  assert(hits[0][2]==384u && hits[0][3]==552u);
  bb62_resize_pending=1u;
  for(tick=385u;tick<768u;tick++)bb62_apply_drum_resize(tick);
  assert(bb52_bars==2u);
  bb62_apply_drum_resize(768u);
  assert(bb52_bars==1u && count[0]==2u);
  bb62_resize_pending=2u;bb430_seq_running=0u;
  bb62_apply_drum_resize(0u);
  assert(bb62_resize_pending==0u && bb52_bars==1u);
  return 0;
}'''
        compile_c(code)

    def test_no_direct_lcd_or_audio_irq_work(self):
        src=SCRIPT.read_text()
        self.assertNotIn('bb62_apply_drum_resize(tick);',src.split('def patch_source(src):')[0])
        self.assertIn("src=edit(src,SEQ_TICK,'    bb52_dispatch_tick(tick);'",src)
        self.assertIn('bb62_resize_pending=0u; /* cancel pending request if transport stops */',src)
        self.assertIn('if((tick%BB52_TICKS_BAR)!=0u)return;',src)
        self.assertIn('bb62_print_midi[bb49_print_count]=bb62_live_midi(key);',src)
        self.assertIn('bb62_seq_midi[k][len+s]=bb62_seq_midi[k][s];',src)
        self.assertIn('b591.require_current_lcd_guard(src)',src)

class ScopingRegression(unittest.TestCase):
    def test_generated_six_note_sidecars_compile_with_scoped_k(self):
        # Compile the exact emitted loop bodies, not just a mock implementation.
        tree=ast.parse(SCRIPT.read_text())
        patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_source')
        slot_assign=next(n for n in ast.walk(patch) if isinstance(n,ast.Assign)
                         and any(isinstance(t,ast.Name) and t.id=='slots' for t in n.targets))
        fragments=[]
        for entry in slot_assign.value.elts:
            old,new=ast.literal_eval(entry.elts[1]),ast.literal_eval(entry.elts[2])
            label=ast.literal_eval(entry.elts[3])
            self.assertIn('for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)',old,label)
            self.assertIn(old,BASE.read_text(),label+' missing from Beta61A source overlay')
            self.assertTrue(new.startswith('for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){'),label)
            self.assertTrue(new.endswith('}'),label)
            self.assertEqual(new.count('{'),1,label)
            self.assertEqual(new.count('}'),1,label)
            self.assertIn('bb61_',new,label)
            self.assertIn('bb62_',new,label)
            fragments.append(new)
        self.assertEqual(len(fragments),10)
        decl=r'''#include <stdint.h>
#include <assert.h>
#define BB60_SEQ_VOICES 6u
static int8_t bb61_seq_octave[6u][64u],bb61_undo_octave[6u][64u],bb61_q_octave[6u][64u];
static uint8_t bb62_seq_midi[6u][64u],bb62_undo_midi[6u][64u],bb62_q_midi[6u][64u];
int main(void){
    uint32_t s=7u,q=8u,step=9u,len=16u;
'''
        program=decl+'\n'.join('    '+f for f in fragments)+'''
    for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)assert(bb62_seq_midi[k][s]==0u);
    return 0;
}
'''
        compile_c(program)
        # This exact old failure must remain a compiler error in our test.
        broken=r'''#include <stdint.h>
#define BB60_SEQ_VOICES 6u
static int8_t bb61_seq_octave[6u][64u];
static uint8_t bb62_seq_midi[6u][64u];
int main(void){uint32_t s=0u;
for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;
bb62_seq_midi[k][s]=0;
return 0;}
'''
        with self.assertRaises(AssertionError):compile_c(broken)

if __name__=='__main__':unittest.main()
