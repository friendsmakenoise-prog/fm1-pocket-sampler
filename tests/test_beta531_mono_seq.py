"""Beta 5.3.1 FM MONO/2-voice sequencer regression tests (host-only)."""
from __future__ import annotations
import ast, pathlib, re, shutil, subprocess, tempfile, unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta531.py'
C=BUILDER.read_text()
TREE=ast.parse(C)

def constant(name):
    for n in TREE.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError('missing literal '+name)

class Tests(unittest.TestCase):
    def test_mode_rules_explicitly_guard_secondary_note_storage(self):
        old=constant('STORAGE_OLD');new=constant('STORAGE_NEW')
        self.assertIn('bb49_mode==1u',new)
        self.assertIn('bb430_seq_event[track][step]=(uint8_t)event;',new)
        self.assertIn('bb48_note2[step]=BB48_NONE;',new)
        self.assertIn('bb440_fm_gate[step]=75u;',new)
        self.assertNotEqual(old,new)
    def test_mono_play_releases_old_gate_before_new_trigger(self):
        x=constant('MONO_PLAY')
        release=x.index('bb48_seq_mask=0u;')
        trigger=x.index('bb48_seq_mask=1u<<mk;')
        self.assertLess(release,trigger)
        self.assertIn('bb48_drive(bb48_held_physical);',x)
        self.assertIn('bb440_fm_gate[step]',x)
        self.assertIn('if(mk>=27u)return;',x)
    def test_live_keyboard_cannot_double_stack_mono_sequence(self):
        x=constant('DRIVE_NEW')
        self.assertIn('bb49_mode==1u && bb48_seq_mask',x)
        self.assertIn('live=0u;',x)
        self.assertIn('bb47_poly_keys(bb50_priority_mask(live,bb48_seq_mask));',x)
        self.assertIn('bb48_seq_mask&=(0u-bb48_seq_mask);',x)
    def test_change_mode_immediately_applies_gates(self):
        self.assertEqual(constant('MODE_NEW').count('bb48_drive('),1)
        self.assertIn('bb49_perf_reset();bb48_drive',constant('MODE_NEW'))
    def test_capture_cancel_only_stale_same_step(self):
        x=constant('RECORD_NEW')
        self.assertIn('bb48_record_step[i]==step',x)
        self.assertIn('bb48_record_note[i]!=note',x)
        self.assertIn('bb48_record_active[i]=0u',x)
    def test_builder_keeps_validated_53_and_new_identity(self):
        self.assertIn('B53=HERE/\'build_beta53.py\'',C)
        self.assertIn('h=_old_materialise()',C)
        self.assertIn("PRODUCT='FM-1_957'",C)
        self.assertIn('MIN_FREE_APP=16384',C)
        self.assertIn('BB01 SIXTEEN DRUMS 956',C)
        self.assertIn('FM MONO SEQ RULES 957',C)
        self.assertIn('app.count(hit[\'coded\'])!=1',C)
        self.assertIn('app.count(sample[\'encoded\'])!=1',C)
    def test_fail_closed_on_obsolete_or_wrong_source(self):
        # Isolate only source transformer helpers; cannot import the whole
        # user-specific SDK/WAV chain on the test host.
        functions={n.name:n for n in TREE.body if isinstance(n,ast.FunctionDef)}
        names=['patch_source','validate_source']
        ns={'b53':type('Base',(),{
            'once':staticmethod(lambda src,old,new,why: src.replace(old,new,1) if src.count(old)==1 else (_ for _ in ()).throw(SystemExit('STOP'))),
            'edit_function':staticmethod(lambda *args: (_ for _ in ()).throw(SystemExit('STOP function missing'))),
        })()}
        ast_tree=ast.fix_missing_locations(ast.Module(body=[functions[x] for x in names],type_ignores=[]))
        exec(compile(ast_tree,str(BUILDER),'exec'),ns)
        with self.assertRaises(SystemExit):ns['patch_source']('unrecognised old source')
        with self.assertRaises(SystemExit):ns['patch_source']('"BBOY STARTUP 956" "BB01 SIXTEEN DRUMS 956"')
    def test_native_c_mono_storage_and_scheduling(self):
        # Exercise the actual C payloads embedded into the patch, not a Python
        # reimplementation of the note editing and dispatch rules.
        storage=constant('STORAGE_NEW')
        mono=constant('MONO_PLAY')
        drive=constant('DRIVE_NEW')
        c=r'''#include <stdint.h>
#define BB430_TRACK_FM 3u
#define BB430_EVENT_EMPTY 255u
#define BB48_NONE 255u
#define BB430_SEQ_STEPS 64u
static uint8_t bb49_mode;
static uint8_t bb430_seq_event[5][64];
static uint8_t bb48_note2[64];
static uint16_t bb48_gate2[64],bb440_fm_gate[64];
static uint8_t bb440_seq_grid[5];
static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;
static uint32_t drive_history[16],drive_count;
static uint32_t last_active,peak_active;
static uint32_t bb440_grid_ticks(uint8_t g){(void)g;return 24u;}
static uint32_t bb49_perf_map(uint32_t x){return x;}
static uint32_t bb50_priority_mask(uint32_t a,uint32_t b){return a|b;}
static void bb47_poly_keys(uint32_t mask){
    uint32_t i,count=0u;last_active=mask;
    for(i=0;i<27u;i++)count+=(mask>>i)&1u;
    if(count>peak_active)peak_active=count;
    if(drive_count<16u)drive_history[drive_count++]=mask;
}
static void bb48_drive(uint32_t notes){
    bb48_held_physical=notes&0x07ffffffu;
''' + drive +r'''
}
static void store(uint32_t track,uint32_t step,uint32_t event){
''' + storage +r'''
}
static void play(uint32_t step,uint32_t abs_tick){
    uint32_t keys[2],n,k,g,d;
    uint16_t gates[2];
    if(step>=64u)return;
''' + mono +r'''
    keys[0]=bb430_seq_event[3][step];keys[1]=bb48_note2[step];
    gates[0]=bb440_fm_gate[step];gates[1]=bb48_gate2[step];
    for(n=0;n<2u;n++){
        k=keys[n];if(k>=27u)continue;
        g=gates[n];d=g/3u;if(d==0u)d=1u;
        bb48_seq_mask|=1u<<k;
        bb48_seq_off_tick[k]=abs_tick+d;
    }
    bb48_drive(bb48_held_physical);
}
int main(void){
    uint32_t s;for(s=0;s<64u;s++){bb430_seq_event[3][s]=255u;bb48_note2[s]=255u;bb440_fm_gate[s]=75u;}
    bb49_mode=0u;store(3u,0u,10u);store(3u,0u,12u);
    if(bb430_seq_event[3][0]!=10u || bb48_note2[0]!=12u)return 1;
    /* Existing two-note step remains stored but must sound single in MONO */
    bb49_mode=1u;drive_count=0u;peak_active=0u;
    play(0u,100u);
    if(bb48_note2[0]!=12u||bb48_seq_mask!=(1u<<10u)||peak_active>1u)return 2;
    /* MONO editing replaces primary and clears second slot */
    bb440_fm_gate[0]=250u;store(3u,0u,14u);
    if(bb430_seq_event[3][0]!=14u||bb48_note2[0]!=255u||bb440_fm_gate[0]!=75u)return 3;
    store(3u,1u,18u);bb440_fm_gate[1]=200u;
    drive_count=0u;peak_active=0u;play(0u,108u);play(1u,110u);
    if(drive_count!=4u || drive_history[2]!=0u ||
       drive_history[3]!=(1u<<18u)||bb48_seq_mask!=(1u<<18u)||peak_active>1u)return 4;
    /* User-held note is suppressed while mono sequencer is active */
    bb48_drive(1u<<5u);
    if(last_active!=(1u<<18u))return 5;
    /* When mono gate ends the held physical note may resume */
    bb48_seq_mask=0u;bb48_drive(1u<<5u);
    if(last_active!=(1u<<5u))return 6;
    /* POLY on a different (untouched) step still permits both voices. */
    bb49_mode=0u;store(3u,2u,4u);store(3u,2u,7u);
    if(bb48_note2[2]!=7u)return 7;
    bb48_seq_mask=0u;play(2u,200u);
    if(bb48_seq_mask!=((1u<<4u)|(1u<<7u)))return 8;
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            src=pathlib.Path(d)/'mono.c';exe=pathlib.Path(d)/'mono'
            src.write_text(c)
            compile_cmd=['cc','-std=c11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)]
            r=subprocess.run(compile_cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,f'native mono scheduling failed {r.returncode}: '+r.stderr)

if __name__=='__main__':unittest.main()
