"""Beta 6.0: six-note chord/SEQ source checks and executable C sequencing model.

Does not flash. Native test compiles the ACTUAL C helper/record functions
extracted from Beta60's Python patch file, rather than a Python translation.
"""
from __future__ import annotations
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/build_beta60.py'

def constants():
    tree=ast.parse(SCRIPT.read_text());found={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            name=node.targets[0].id
            if name in ('EXTRA_STATE','STEP_PLAY_C','FINISH_C','PRESS_C','CANCEL_C','ARP_DRIVE_C','PRODUCT'):
                found[name]=ast.literal_eval(node.value)
    assert len(found)==7,found.keys()
    return found

class SixNoteSequencing(unittest.TestCase):
    def test_exact_capacity_product_and_source_guards(self):
        d=constants();src=SCRIPT.read_text()
        self.assertEqual(d['PRODUCT'],'FM-1_965')
        self.assertIn('_Static_assert(BB60_SEQ_VOICES==BB55_POLY_VOICES',d['EXTRA_STATE'])
        self.assertIn('if(bb48_note2[step]==BB48_NONE)',d['EXTRA_STATE'])
        self.assertIn('if(bb60_note_at(step,slot)==note)',d['PRESS_C'])
        self.assertIn('bb60_gate_set(step,slot,dt);',d['FINISH_C'])
        self.assertIn('if(k>=27u || (seen&(1u<<k)))continue;',d['STEP_PLAY_C'])
        self.assertIn('bb60_undo_note[j][s]=bb60_note[j][s]',src)
        self.assertIn('bb60_note[j][s]=bb60_undo_note[j][s]',src)
        self.assertIn('bb60_q_note[j][q]=bb60_note[j][s]',src)
        self.assertIn('bb60_note[j][s]=bb60_q_note[j][s]',src)
        self.assertIn('if(bb49_mode==3u && bb48_held_physical)',d['ARP_DRIVE_C'])
        self.assertIn('bb47_poly_keys(mapped);',d['ARP_DRIVE_C'])
        for key in ('b591.validate_source(src)', 'b591.require_current_lcd_guard(src)',
                    'base.base.patch_stock_fwsc(raw,app,PRODUCT)',
                    'b58.DRUM_TAKE','b58.DRUM_WAIT','b58.DRUM_DISPATCH',
                    'if func(src,sig)!=old:', 'app.count(b\'FM-1_965\')!=2'):
            self.assertIn(key,src)
    def test_native_C_six_note_gate_capture_clear_and_playback(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('native C compiler unavailable')
        d=constants()
        head=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB55_POLY_VOICES 6u
#define BB60_SEQ_VOICES 6u
#define BB60_EXTRA_SLOTS 4u
#define BB430_SEQ_STEPS 64u
#define BB430_TRACK_FM 3u
#define BB430_EVENT_EMPTY 255u
#define BB48_NONE 255u
#define BB440_INFO_MASK 0x001u
static uint8_t bb430_seq_event[5][BB430_SEQ_STEPS];
static uint16_t bb440_fm_gate[BB430_SEQ_STEPS],bb48_gate2[BB430_SEQ_STEPS];
static uint8_t bb48_note2[BB430_SEQ_STEPS];
static uint8_t bb440_seq_grid[5],bb440_seq_edit_step[5];
static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;
static uint8_t bb48_record_active[6],bb48_record_note[6],bb48_record_step[6],bb48_record_slot[6];
static uint32_t bb48_record_begin[6],bb440_transport_tick;
static uint8_t bb440_record_track=BB430_TRACK_FM,bb440_recording_active=1u,bb430_seq_running=1u;
static uint32_t route_calls;
static uint32_t bb440_grid_ticks(uint32_t grid){(void)grid;return 24u;}
static void bb431_seq_mark(uint32_t v){(void)v;}
static void bb48_drive(uint32_t n){(void)n;++route_calls;}
'''
        # Use the real Beta60 C functions: no hand-translation of note/gate logic.
        c=head+d['EXTRA_STATE']+'\n'+d['STEP_PLAY_C']+'\n'+d['FINISH_C']+'\n'+\
          r'''static void bb48_record_release(uint32_t physical){
            for(uint32_t i=0u;i<BB60_SEQ_VOICES;i++)if(bb48_record_active[i] &&
               !(physical&(1u<<bb48_record_note[i])))bb48_record_finish(i);
          }
''' + d['PRESS_C']+'\n'+d['CANCEL_C']+r'''
int main(void){
    for(uint32_t s=0u;s<64u;s++){
        bb430_seq_event[BB430_TRACK_FM][s]=BB430_EVENT_EMPTY;
        bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;bb440_fm_gate[s]=75u;
        for(uint32_t i=0u;i<4u;i++){
            bb60_note[i][s]=BB48_NONE;bb60_gate[i][s]=75u;
        }
    }
    /* Six separate pitches fit in one step; the seventh must be rejected. */
    for(uint32_t i=0u;i<6u;i++)assert(bb60_store_note(0u,3u+i)==1u);
    assert(bb60_store_note(0u,9u)==0u);
    for(uint32_t i=0u;i<6u;i++)assert(bb60_note_at(0u,i)==3u+i);
    assert(bb60_store_note(0u,5u)==1u); /* duplicate doesn't take a slot */
    for(uint32_t i=0u;i<6u;i++){
        bb440_transport_tick=100u+i;
        bb48_record_press(i+3u);
    }
    for(uint32_t i=0u;i<6u;i++)assert(bb48_record_active[i]);
    bb440_transport_tick=120u;
    bb48_record_release(0u); /* six note-offs with independent times */
    for(uint32_t i=0u;i<6u;i++){
        assert(!bb48_record_active[i]);
        assert(bb60_gate_at(0u,i)==(uint32_t)((120u-100u-i)*100u+12u)/24u);
    }
    bb48_step_play(0u,200u);
    for(uint32_t i=0u;i<6u;i++){
        assert((bb48_seq_mask & (1u<<(i+3u)))!=0u);
        assert(bb48_seq_off_tick[i+3u]>200u);
    }
    assert(route_calls>0u);
    assert(bb60_six_lowest(0x07FFFFFFu)==0x3Fu);
    assert(bb60_six_lowest((1u<<25u)|(1u<<26u))==((1u<<25u)|(1u<<26u)));
    /* Clear/replace slot, releasing note seven leaves the other six intact. */
    bb430_seq_event[BB430_TRACK_FM][0]=BB430_EVENT_EMPTY;
    assert(bb60_store_note(0u,11u)==1u);
    assert(bb60_note_at(0u,0u)==11u);
    for(uint32_t i=1u;i<6u;i++)assert(bb60_note_at(0u,i)==BB48_NONE);
    bb48_record_active[0]=1u;
    bb48_record_cancel();
    assert(bb48_record_active[0]==0u);
    return 0;
}
'''
        # Actual sequence timing rounds dt*100/g with integer arithmetic.
        c=c.replace('==((120u-100u-i)*100u+12u)/24u', '==(((120u-100u-i)*100u+12u)/24u)')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'beta60_c_test.c';exe=Path(tmp)/'beta60_c_test';path.write_text(c)
            proc=subprocess.run([cc,'-std=c11','-O0','-Wno-unused-function',str(path),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
    def test_native_C_arp_has_no_six_note_preroll_chord(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('native C compiler unavailable')
        arp=constants()['ARP_DRIVE_C']
        head=r'''
#include <stdint.h>
#include <assert.h>
#define BB49_MASK 0x07FFFFFFu
static uint8_t bb49_mode=3u,bb49_arp_note=255u;
static uint32_t bb48_seq_mask=0x3Fu,bb48_held_physical,output,drive_count;
static uint32_t bb49_perf_map(uint32_t physical){
    if(bb49_mode==3u)return bb49_arp_note<27u?(1u<<bb49_arp_note):0u;
    return physical;
}
static void bb47_poly_keys(uint32_t notes){output=notes;drive_count++;}
'''
        tail=r'''
int main(void){
    /* Already sequenced six-note chord must NOT leak into new live ARP. */
    bb48_drive(0x3Fu);assert(drive_count==1u);assert(output==0u);
    bb49_arp_note=4u;bb48_drive(0x3Fu);assert(output==(1u<<4u));
    /* Stored sequence still plays when physical keys are released. */
    bb48_drive(0u);assert(output==0x3Fu);
    /* POLY remains six-note live plus sequenced notes as before. */
    bb49_mode=0u;bb48_drive(0xFC0u);assert(output==(0xFC0u|0x3Fu));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            code=Path(tmp)/'arp.c';exe=Path(tmp)/'arp';code.write_text(head+arp+tail)
            proc=subprocess.run([cc,'-std=c11','-O0',str(code),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_source_patch_requires_prior_591_validation(self):
        src=SCRIPT.read_text()
        self.assertLess(src.index('b591.validate_source(src)'),src.index("# All real-time/boot/drum paths MUST"))
        self.assertIn('CANDIDATE ONLY: independent binary+report audit required BEFORE FLASH',src)

if __name__=='__main__':unittest.main()

# End-to-end source-patch fixture: exercises every C anchor and the actual
# inherited Beta591 source validator with a realistic SEQ2 synthetic fragment.
class SixNoteSourcePatchFixture(unittest.TestCase):
    def test_complete_overlay_on_minimal_inherited_source(self):
        import test_beta58_six_voice_cpu as t58
        import test_beta591_idle_lcd as t591
        old=t591.extract()['patch_source'](t591.fixture())
        # The abbreviated Beta58/591 UI fixture omits unchanged text rows.
        # Full hardware source includes this label from beta49/performance.inc.
        a,b=t58.bounds(old,'static void bb49_render_perf(uint16_t *px,uint32_t sy)')
        old=old[:b-1]+' bb903_text(px,sy,8u,201u,\"HOLD 2-4 KEYS + SEL USER\",BB_GREEN,1);\n'+old[b-1:]
        fs={
         'static void bb440_clear_track(uint32_t track)':'''static void bb440_clear_track(uint32_t track){
           for(uint32_t s=0u;s<64u;s++){
             if (track==BB430_TRACK_FM) bb440_fm_gate[s]=75u;
           }
         }''',
        }
        for sig,new in fs.items():
            a,b=t58.bounds(old,sig);old=old[:a]+new+old[b:]
        old+='''
static uint8_t bb48_q_note2[BB430_SEQ_STEPS];static uint16_t bb48_q_gate2[BB430_SEQ_STEPS];
static uint8_t bb48_record_active[2],bb48_record_note[2],bb48_record_step[2],bb48_record_slot[2];
static uint32_t bb48_record_begin[2];
static void bb49_capture_chord(uint32_t physical){
  uint32_t count=0u,i=0u,root=0u;
  if(count<4u)bb49_user_intervals[count++]=(int8_t)(i-root);
}
static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick){
  uint32_t keys[2],gates[2],n,k;
  keys[0]=bb430_seq_event[BB430_TRACK_FM][step];
  keys[1]=bb48_note2[step];
  gates[0]=bb440_fm_gate[step];gates[1]=bb48_gate2[step];
  for(n=0u;n<2u;n++){k=keys[n];if(k>=27u || (n==1u && k==keys[0]))continue;}
  bb48_drive(bb48_held_physical);
}
static void bb48_record_finish(uint32_t idx){
  if(idx>=2u || !bb48_record_active[idx])return;
  uint32_t step=bb48_record_step[idx],dt=12u;
  bb48_record_active[idx]=0u;
  if(bb48_record_slot[idx]==0u)bb440_fm_gate[step]=(uint16_t)dt;
  else bb48_gate2[step]=(uint16_t)dt;
}
static void bb48_record_release(uint32_t physical){
  uint32_t i;for(i=0u;i<2u;i++)if(bb48_record_active[i] &&
       !(physical&(1u<<bb48_record_note[i])))bb48_record_finish(i);
}
static __attribute__((noinline,used)) void bb48_record_press(uint32_t note){
  uint32_t step=0u,i,slot;
  if(bb430_seq_event[BB430_TRACK_FM][step]==note)slot=0u;
  else if(bb48_note2[step]==note)slot=1u;
  else return;
  for(i=0u;i<2u;i++)if(bb48_record_active[i])break;
  if(i>=2u)return;
  bb48_record_active[i]=1u;bb48_record_slot[i]=(uint8_t)slot;
  if(slot==0u)bb440_fm_gate[step]=75u;
  else bb48_gate2[step]=75u;
}
static void bb48_record_cancel(void){bb48_record_active[0]=0u;bb48_record_active[1]=0u;}
static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing){
    if(track==BB430_TRACK_DR){bb430_seq_event[track][step]|=(uint8_t)event;}
    else {
        if(track==BB430_TRACK_FM){
            uint8_t first=bb430_seq_event[track][step];
            if(first==BB430_EVENT_EMPTY){bb430_seq_event[track][step]=(uint8_t)event;bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]==BB48_NONE){bb48_note2[step]=(uint8_t)event;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]!=(uint8_t)event)return;
        }else bb430_seq_event[track][step]=(uint8_t)event;
    }
    (void)local;(void)free_timing;
}
static void bb440_capture_undo(uint32_t track){
  uint32_t s;for(s=0u;s<64u;s++){
    if(track==BB430_TRACK_FM){bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];}
  }
}
static __attribute__((noinline,used)) void bb440_undo(void){
  uint32_t s,t=BB430_TRACK_FM;
  for(s=0u;s<64u;s++){
    if (t==BB430_TRACK_FM) { bb440_fm_gate[s]=bb440_undo_fm_gate[s];bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s]; }
  }
}
static __attribute__((noinline,used)) void bb431_seq_clear_current(void){
  uint32_t track=BB430_TRACK_FM,step=0u;
  if(track==BB430_TRACK_DR)bb430_seq_event[track][step]&=0u;
  else bb430_seq_event[track][step]=BB430_EVENT_EMPTY;
  if(track==BB430_TRACK_FM){bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}
}
static __attribute__((noinline,used)) void bb440_quantize_current(void){
    uint8_t qnote[BB430_SEQ_STEPS];uint16_t qgate[BB430_SEQ_STEPS],qbest[BB430_SEQ_STEPS];
    uint32_t s=0u,q=0u,dist=0u,t=BB430_TRACK_FM;
    for(s=0u;s<BB430_SEQ_STEPS;s++){qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;}
    if(dist<qbest[q]){qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];}
    for(s=0u;s<BB430_SEQ_STEPS;s++){
      if(t==BB430_TRACK_FM){bb440_fm_gate[s]=75u;bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];}
    }
}
static void bb440_half_double(uint32_t tool){
  uint32_t t=BB430_TRACK_FM,s,len=4u;
  for(s=len;s<BB430_SEQ_STEPS;s++){
    if(t==BB430_TRACK_FM){bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;}
  }
  for(s=0u;s<len;s++){
    if (t==BB430_TRACK_FM){bb440_fm_gate[len+s]=bb440_fm_gate[s];bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];}
  }
  (void)tool;
}
static void bb430_init(void){
  for(uint32_t s=0u;s<64u;s++){
    bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;
  }
}
static void bb430_render_seq(uint16_t *px,uint32_t sy){
  bb903_text(px,sy,0u,0u,"FM POLY2",BB40_PINK,1);
}
static __attribute__((noinline,used)) void bb430_seq_stop(void){
  bb48_record_cancel();
}
'''
        # The miniature inherited source fixture omits unchanged ARP drive.
        # Supply the original Beta4.9 path so Beta6.0 can verify/replace it.
        old+='''
static __attribute__((noinline,used)) void bb48_drive(uint32_t notes){
    bb48_held_physical=notes&0x07FFFFFFu;
    bb47_poly_keys(bb49_perf_map(bb48_held_physical) | bb48_seq_mask);
}
'''
        tree=ast.parse(SCRIPT.read_text());ns={}
        class Fake59:
            func=staticmethod(t58.func)
            edit=staticmethod(t58.edit)
            @staticmethod
            def once(src,old,new,label):
                if src.count(old)!=1:raise SystemExit('STOP: missing source anchor '+label)
                return src.replace(old,new,1)
        class Fake591:
            validate_source=staticmethod(t591.extract()['validate_source'])
            require_current_lcd_guard=staticmethod(t591.extract()['require_current_lcd_guard'])
        class Fake58:
            pass
        for f in ('CHORD_SIG','FM_REC','RENDER_SIG','ALLOC_SIG','OFF_SIG','PRIOR_SIG','AUDIO_STOP','DRUM_TAKE','DRUM_WAIT','DRUM_DISPATCH','PERF_CONTROLS','PERF_RENDER','DRUM_CLEAR'):
            setattr(Fake58,f,getattr(t591.extract()['b58'],f))
        ns.update(b59=Fake59,b591=Fake591,b58=Fake58)
        ns.update(VOICE_RENDER=Fake58.RENDER_SIG,PERF_MAP=Fake58.CHORD_SIG,ARP_CONTROLS=Fake58.PERF_CONTROLS,
                  CHORD_RECORD=Fake58.FM_REC,PERF_UI=Fake58.PERF_RENDER,
                  DR_CLEAR=Fake58.DRUM_CLEAR)
        selected={'PROMOTE','EXTRA_STATE','STEP_PLAY_C','FINISH_C','PRESS_C','CANCEL_C','PRODUCT',
                  'PERF_MAP','ARP_DRIVE','ARP_DRIVE_C','CHORD_RECORD','CAPTURE','PERF_UI','VOICE_RENDER','DR_CLEAR',
                  'STORAGE','STEP_PLAY','RECORD_FINISH','RECORD_RELEASE','RECORD_PRESS',
                  'RECORD_CANCEL','UNDO_SAVE','UNDO_RESTORE','SEQ_CLEAR','QUANTISE','LENGTH','SEQ_INIT','SEQ_DISPLAY'}
        for n in tree.body:
            if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
                if n.targets[0].id in selected:
                    try:ns[n.targets[0].id]=ast.literal_eval(n.value)
                    except (ValueError,TypeError):pass
        ns['PROMOTE']=ast.literal_eval([n.value for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='PROMOTE'][-1])
        names={'func','edit','once','replace_body','patch_source','validate_source'}
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(SCRIPT),'exec'),ns)
        result=ns['patch_source'](old)
        ns['validate_source'](result)
        self.assertEqual(result.count('FM SIX NOTE CHORD SEQ 965'),1)
        self.assertIn('FM-1_965',result)
        self.assertLess(result.index('#define BB60_SEQ_VOICES 6u'),
                        result.index('static uint8_t bb48_record_active[BB60_SEQ_VOICES]'))
        self.assertLess(result.index('static uint8_t bb48_record_active[BB60_SEQ_VOICES]'),
                        result.index('static uint32_t bb48_record_begin[BB60_SEQ_VOICES]'))
        self.assertLess(result.index('#define BB60_SEQ_VOICES 6u'),
                        result.index('_Static_assert(BB60_SEQ_VOICES==BB55_POLY_VOICES'))
        self.assertEqual(t58.func(result,'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'),
                         ns['ARP_DRIVE_C'].rstrip())
        self.assertIn('bb48_drive(fm1_in.notes&BB49_MASK);',
                      t58.func(result,'static void bb49_perf_controls(void)'))
        self.assertEqual(t58.func(result,'static __attribute__((noinline,used)) void bb430_seq_stop(void)'),
                         t58.func(old,'static __attribute__((noinline,used)) void bb430_seq_stop(void)'))
        for sig in (Fake58.RENDER_SIG,Fake58.ALLOC_SIG,Fake58.DRUM_TAKE,Fake58.DRUM_WAIT):
            self.assertEqual(t58.func(result,sig),t58.func(old,sig))
        with self.assertRaises(SystemExit):ns['patch_source'](result)
