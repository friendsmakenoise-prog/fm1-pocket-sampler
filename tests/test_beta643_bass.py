"""Standalone native-C and static integration checks for Beta 6.4 overlay."""
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta643.py'
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/build-hardware-beta643-macos.sh'

def literal(name):
    tree=ast.parse(P.read_text())
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError('no source literal '+name)

STUB='''#include <stdint.h>
#include <assert.h>
#define BB_MSFA_N 64u
#define BB40_ENC_K1 0u
#define BB40_ENC_K2 1u
#define BB40_ENC_K3 2u
#define BB40_ENC_K4 3u
#define BB40_ENC_ALGORITHM 4u
#define BB40_ENC_PRESETS 5u
#define FM1_NENC 7u
#define FM1_TICKS_PER_US 1u
static uint32_t note_on_count,last_note,noteoff_count;
typedef struct {uint8_t key;} bb_msfa_voice_t;
static void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *patch,uint8_t midi,uint8_t vel){(void)patch;(void)vel;v->key=midi;last_note=midi;note_on_count++;}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){(void)v;noteoff_count++;}
static uint32_t bb430_seq_running,bb440_transport_tick;
static uint8_t bb430_page;
static uint16_t bb430_bpm=120;
static uint32_t dirty;
static void bb430_mark_page(void){dirty++;}
static uint32_t fm1_ticks(void){return 0;}
static struct {int32_t enc_steps[7];} fm1_in;
'''

def run_c(s):
    cc=shutil.which('clang') or shutil.which('cc') or shutil.which('gcc')
    if not cc: raise unittest.SkipTest('host C compiler missing')
    with tempfile.TemporaryDirectory() as td:
        source=Path(td)/'bass.c';exe=Path(td)/'bass';source.write_text(s)
        p=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',
              '-Wno-unused-function','-Wno-unused-variable',str(source),'-o',str(exe)],capture_output=True,text=True)
        if p.returncode:raise AssertionError(p.stderr)
        r=subprocess.run([str(exe)],capture_output=True,text=True)
        if r.returncode:raise AssertionError('native test code '+str(r.returncode)+'\n'+r.stderr)

class BassTests(unittest.TestCase):
    def test_mono_note_and_transposition(self):
        run_c(STUB+literal('BASS_STATE')+literal('BASS_HELPERS')+'''
int main(void){
 bb65_init();
 for(unsigned i=0;i<64;i++)assert(bb65_pattern[i]==255);
 bb65_note_on(0);assert(last_note==24);
 bb65_note_on(12);assert(last_note==36);
 bb65_note_on(26);assert(last_note==50);
 unsigned n=note_on_count;bb65_note_on(27);assert(note_on_count==n);
 bb65_stop_note();assert(noteoff_count==1);
 bb65_stop_note();assert(noteoff_count==1);
 assert(bb65_level==75 && !bb65_muted);
 return 0;
}''')

    def test_bass_pattern_transport_gate_record_clear_and_undo(self):
        run_c(STUB+literal('BASS_STATE')+literal('BASS_HELPERS')+'''
int main(void){
 bb65_init(); bb65_pattern[0]=5;bb65_pattern[1]=8;
 bb430_seq_running=1;bb65_tick(0);assert(last_note==29 && bb65_seq_note==5);
 bb65_tick(18);assert(bb65_seq_note==255);
 bb65_tick(24);assert(last_note==32 && bb65_seq_note==8);
 bb65_tick(42);assert(bb65_seq_note==255);
 bb65_snapshot();bb65_pattern[1]=255;bb65_restore();assert(bb65_pattern[1]==8);
 bb65_stop_transport();assert(bb65_seq_note==255);
 bb65_init();bb430_page=BB65_PAGE_BASS_SEQ;bb430_seq_running=0;
 bb65_edit_step=4;bb65_input(1u<<9);
 assert(bb65_pattern[4]==9 && last_note==33);
 bb65_input(0); assert(bb65_active_note==255);
 bb65_record=1;bb430_seq_running=1;bb440_transport_tick=48;
 bb65_input(1u<<4);assert(bb65_pattern[2]==4);
 return 0;
}''')

    def test_arpeggio_order_and_independent_live_input(self):
        run_c(STUB+literal('BASS_STATE')+literal('BASS_HELPERS')+'''
int main(void){
 bb65_init();bb65_held=(1u<<2)|(1u<<6)|(1u<<8);
 bb65_arp=1;assert(bb65_arp_pick(bb65_held)==2);
 assert(bb65_arp_pick(bb65_held)==6);
 assert(bb65_arp_pick(bb65_held)==8);
 bb65_arp_index=0;bb65_arp=2;
 assert(bb65_arp_pick(bb65_held)==8);
 assert(bb65_arp_pick(bb65_held)==6);
 assert(bb65_arp_pick(bb65_held)==2);
 bb65_arp=0;bb65_held=0;
 bb65_input(1u<<3);assert(last_note==27);
 bb65_input(0);assert(bb65_active_note==255);
 return 0;
}''')

    def test_bass_seed_exact_155_byte_pinned_dx7_vced(self):
        import hashlib,re
        src=literal('BASS_STATE')
        m=re.search(r'BB65_INIT_VCED\[155\]\s*=\s*\{(.*?)\};',src,re.S)
        self.assertIsNotNone(m)
        numbers=[int(x) for x in re.findall(r'\d+',m.group(1))]
        self.assertEqual(len(numbers),155,'All 155 VCED bytes must be explicitly initialised')
        self.assertEqual(hashlib.sha256(bytes(numbers)).hexdigest(),'1c3cbb890f515f7604891ddde2ced898d465060a3f50fbbf762d0d8f3bb5a2cb')

    def test_bass_preset_generation_is_bounded_and_distinct(self):
        run_c(STUB+literal('BASS_STATE')+literal('BASS_HELPERS')+'''
int main(void){
 uint8_t p[155];uint32_t diff=0;uint8_t old[155];
 bb65_preset=0;bb65_patch(old);
 assert(old[134]==31);
 for(uint32_t k=0;k<6;k++){
   bb65_preset=(uint8_t)k;bb65_patch(p);
   assert(p[134]==31 && p[5u*21u+16u]>0);
   for(uint32_t j=0;j<155;j++)if(p[j]!=old[j])diff++;
 }
 assert(diff>10);
 return 0;
}''')

    def test_ui_and_source_integrations(self):
        s=P.read_text();home=literal('HOME_UI');ui=literal('BASS_UI')
        for phrase in ('BB65_PAGE_BASS_SEQ','bb65_tick(tick);','bb65_stop_transport();',
             'bb65_bass__NO','bb65_note_on(k);','bb65_level', 'bb65_controls()',
             'bb65_muted^=1u','bb65_snapshot()'):
            if phrase=='bb65_bass__NO':self.assertNotIn(phrase,s)
            else:self.assertIn(phrase,s)
        self.assertIn('bb903_text(px,sy,173,214,"BAT"',home)
        self.assertIn('bb430_box(px,sy,162,34,72,82',home)
        self.assertIn('BASS',home)
        self.assertIn('SEQ BASS',ui)
        self.assertIn('bb65_render_seq',ui)
        self.assertIn('FM_RENDER=b.SAMPLER_MIX',s)
        self.assertIn('LOOP=b.b63.NORMAL_LOOP',s)
        self.assertIn('b.b63.b58.ALLOC_SIG',s)
        self.assertIn('b.b63.AUDIO_SERVICE',s)
        self.assertIn('b.b63.b63.fix_legacy_poly_caption(app)',s)
        for obsolete in ('FM_RENDER=b.FM_RENDER', 'LOOP=b.NORMAL_LOOP',
                         'b.b58.ALLOC_SIG', 'b.AUDIO_SERVICE',
                         'b.b63.b62.fix_legacy_poly_caption(app)'):
            self.assertNotIn(obsolete,s)
        self.assertIn('b.validate_source(src)',s)
        self.assertIn("'FM-1_974'",s)
        self.assertTrue(SCRIPT.is_file())
        self.assertIn('build_beta643.py',SCRIPT.read_text())

if __name__=='__main__':unittest.main()

class DiagnosticBassAudioRegression(unittest.TestCase):
    def test_key_counter_and_reference_patch_and_note_range(self):
        run_c(STUB+literal('BASS_STATE')+literal('BASS_HELPERS')+r'''
int main(void){
 uint8_t patch[155];
 bb65_init();
 bb65_preset=0; bb65_note_on(0);
 assert(last_note==24 && bb65_diag_key==0 && bb65_diag_triggers==1);
 bb65_patch(patch);assert(patch[134]==31);
 bb65_preset=5;bb65_input(0);bb65_note_on(0);
 assert(last_note==60 && bb65_diag_key==0 && bb65_diag_triggers==2);
 bb65_note_on(26);assert(last_note==86 && bb65_diag_triggers==3);
 assert(bb65_level==75 && bb65_muted==0);
 bb65_diag_peak=321;bb430_page=BB65_PAGE_BASS;
 bb65_diag_refresh(400000);assert(bb65_diag_shown_peak==321);
 assert(dirty>0);
 return 0;
}''')
    def test_diagnostic_overlay_integrity(self):
        import re
        src=P.read_text()
        self.assertIn('bb65_diag_refresh(now);',src)
        self.assertIn('amp=(uint32_t)(bass>=0?bass:-bass)>>10;',src)
        self.assertIn('bb65_diag_peak=(uint16_t)amp',src)
        self.assertIn('(bb65_preset==5u?60u:24u)',src)
        self.assertIn('BB65_INIT_VCED[i]',src)
        self.assertIn('if(bb65_preset==5u)',src)
        self.assertIn("PRODUCT='FM-1_974'",src)
        self.assertIn('BASS SEVENTH VOICE 974',src)
        ui=literal('BASS_UI')
        self.assertIn('"PK"',ui)
        self.assertIn('"ON"',ui)
        self.assertIn('"K"',ui)
        self.assertIn('"TEST C4"',literal('BASS_STATE'))
        self.assertEqual(len(re.findall(r'bb65_diag_peak',src))>=5,True)
