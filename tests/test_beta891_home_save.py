"""Offline pinned FM-1_783 HOME SAVE / REC separation tests."""
from __future__ import annotations
import hashlib, importlib.util, re, shutil, subprocess, sys, tempfile, unittest, zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta891_home_save_controls as mod
FIXTURE=ROOT/'tests/fixtures/beta891_fm781_main.c.zlib'

class TestBeta891MainSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=zlib.decompress(FIXTURE.read_bytes()).decode()
        cls.new=mod.patch(cls.old)

    def test_pinned_source_fingerprint(self):
        self.assertEqual(mod.sha(self.old),mod.PARENT_SHA)
        self.assertEqual(mod.sha(self.new),mod.TARGET_SHA)

    def test_reversible_exact(self):
        self.assertEqual(mod.shadow(self.new),self.old)

    def test_fails_closed_on_unknown_base(self):
        with self.assertRaises(ValueError):mod.patch(self.old+'\n')
        with self.assertRaises(ValueError):mod.shadow(self.new+'\n')

    def test_save_is_button_bit9_rec_remains_bit13(self):
        self.assertIn('#define BB783_BTN_SAVE 9u',self.new)
        self.assertIn('#define BB430_BTN_REC 13u',self.new)
        self.assertEqual(self.new.count(mod.MARKER),1)

    def test_home_only_owns_save(self):
        self.assertIn('if (bb430_page==BB430_PAGE_HOME)owned|=(1u<<BB783_BTN_SAVE);',self.new)
        self.assertIn('bb783_home_save_controls(p,r,now,notes);',self.new)
        self.assertNotIn('bb71_home_rec_controls(p,r,now,notes);',self.new)
        self.assertIn('if (p&(1u<<BB430_BTN_REC)) { bb440_cycle_rec_mode(); return; }',self.new)
        self.assertIn('if (p&(1u<<BB430_BTN_REC)) bb40_manual_toggle();',self.new)
        self.assertIn('if(p&(1u<<BB430_BTN_REC)){bb66_rec_button();return;}',self.new)

    def test_home_footer_and_light(self):
        self.assertIn('"SAVE / HOLD LOAD"',self.new)
        self.assertNotIn('"REC SAVE / HOLD LOAD"',self.new)
        self.assertIn('avail|=(1u<<BB430_BTN_SEL)|(1u<<BB783_BTN_SAVE); break;',self.new)
        self.assertEqual(self.new.count('bb783_home_save_controls'),2)

    def test_firmware_parameters_unaffected(self):
        for key in ('#define BB77_RING 2560u','bb77_tail=220500u;',
                    'BB882 FIVE SECOND TAIL FADE 781',
                    'BB881 WET OUTPUT DECLICK 780','BB87 DUAL COMP 773',
                    'BBOY RAM SAVE SEQ 71 STAGE C'):
            self.assertEqual(self.old.count(key),self.new.count(key),key)

    def test_stage_d_fx_patch_untouched(self):
        fx=(ROOT/'hardware/ac791n/tools/beta89_fx_recall_controls.py')
        if not fx.is_file():self.skipTest('No installed prior Beta89 FX patch')
        import beta89_fx_recall_controls as ctrl
        self.assertEqual(ctrl.DSP_MAIN_SHA,mod.PARENT_SHA)
        self.assertEqual(ctrl.MARKER,'BB89 FULL FX PROJECT RECALL 782')

    def test_source_level_no_flash_writes_added(self):
        additions='\n'.join(new for old,new,label in mod.EDITS)
        for token in ('fl_write(', 'fl_erase(', 'ota_prog(', 'ota_erase(', 'flash_write(', 'flash_erase('):
            self.assertNotIn(token,additions)

    def test_native_hold_semantics_and_rec_independence(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('Native C compiler unavailable')
        fragment=self.new.split('static void bb783_home_save_controls',1)[1].split('\nstatic void bb430_handle_buttons',1)[0]
        function='static void bb783_home_save_controls'+fragment
        harness=r'''
#include <stdint.h>
#define BB783_BTN_SAVE 9u
#define BB430_BTN_REC 13u
#define BB430_PAGE_HOME 0u
#define BB783_SAVE_HOLD_MS 900u
#define FM1_TICKS_PER_US 1u
static uint32_t bb430_page;
static uint8_t bb691_open, bb690_open, bb686_page;
static uint32_t bb783_save_down_time;
static uint8_t bb783_save_tracking, bb783_save_long;
static struct { uint32_t buttons; } fm1_in;
static int saves,loads;
static void bb71_take_snapshot(uint32_t notes){(void)notes;saves++;}
static void bb71_restore_snapshot(uint32_t notes){(void)notes;loads++;}
'''+function+r'''
int main(void){
 const uint32_t S=1u<<BB783_BTN_SAVE, R=1u<<BB430_BTN_REC;
 /* Tap SAVE: captures exactly once, release occurs before 900ms. */
 fm1_in.buttons=S;bb783_home_save_controls(S,0,100,0);
 fm1_in.buttons=0;bb783_home_save_controls(0,S,150,0);
 if(saves!=1 || loads!=0)return 1;
 /* Hold SAVE: one recall after >=900ms, and NO new capture on release. */
 fm1_in.buttons=S;bb783_home_save_controls(S,0,200,0);
 fm1_in.buttons=S;bb783_home_save_controls(0,0,900199,0);
 if(loads!=0)return 2;
 bb783_home_save_controls(0,0,900200,0);
 fm1_in.buttons=0;bb783_home_save_controls(0,S,900300,0);
 if(saves!=1 || loads!=1)return 3;
 /* Holding or tapping REC on HOME does NOT invoke snapshot/recall. */
 fm1_in.buttons=R;bb783_home_save_controls(R,0,1000000,0);
 bb783_home_save_controls(0,0,2000000,0);
 fm1_in.buttons=0;bb783_home_save_controls(0,R,2100000,0);
 if(saves!=1 || loads!=1)return 4;
 /* SAVE on another page cannot invoke project snapshot. */
 bb430_page=2;fm1_in.buttons=S;bb783_home_save_controls(S,0,2200000,0);
 fm1_in.buttons=0;bb783_home_save_controls(0,S,2200100,0);
 if(saves!=1 || loads!=1)return 5;
 /* Short SAVE again still works following a canceled gesture. */
 bb430_page=BB430_PAGE_HOME;fm1_in.buttons=S;bb783_home_save_controls(S,0,2300000,0);
 fm1_in.buttons=0;bb783_home_save_controls(0,S,2300100,0);
 if(saves!=2 || loads!=1)return 6;
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'test.c'; exe=Path(d)/'test';c.write_text(harness)
            r=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',str(c),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)

if __name__=='__main__':unittest.main()
