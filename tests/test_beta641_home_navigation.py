"""Regression for FM-1_971 Bass tile inaccessible from four-item Home selector.

Compile the exact new Home selector and page-entry functions as C11; exercise all
five encoder positions, forward/reverse wrapping and Bass page routing.
"""
from __future__ import annotations
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta641.py'
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/build-hardware-beta641-macos.sh'

def source_literal(name):
    for node in ast.parse(P.read_text()).body:
        if isinstance(node,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('missing '+name)

C_STUB=r'''#include <stdint.h>
#include <assert.h>
#define BB40_ENC_SELECT 6u
#define FM1_NENC 7u
#define BB430_PAGE_HOME 0u
#define BB430_PAGE_SAMPLER 1u
#define BB430_PAGE_SYNTH 2u
#define BB430_PAGE_DRUM 3u
#define BB430_PAGE_MIXER 4u
#define BB65_PAGE_BASS 6u
static uint8_t bb430_page, bb430_home_sel,bb40_edit_mode,bb40_edit_stage;
static uint32_t dirty=0,clean=0,quiet=0;
static uint32_t bb410_active_track;
static struct {uint8_t edit_stage;} bb410_track_state[3]={{7},{8},{9}};
static struct {int32_t enc_steps[FM1_NENC];} fm1_in;
static void bb430_mark_page(void){dirty++;}
static void bb430_leave_sampler_performance(void){clean++;}
static void bb430_silence_input_edges(uint32_t notes){(void)notes;quiet++;}
'''

class HomeNavigation(unittest.TestCase):
    def test_real_home_control_and_entry_compiles_and_routes_all_five(self):
        cc=shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
        if not cc:self.skipTest('native C compiler missing')
        program=C_STUB+source_literal('HOME_NAV')+'\n'+source_literal('HOME_ENTRY')+r'''
int main(void){
    static const uint8_t pages[5]={BB430_PAGE_SAMPLER,BB430_PAGE_SYNTH,
          BB65_PAGE_BASS,BB430_PAGE_DRUM,BB430_PAGE_MIXER};
    for(uint32_t i=0;i<5u;i++){
        bb430_home_sel=(uint8_t)i;bb430_page=BB430_PAGE_HOME;
        uint32_t old=quiet;
        bb430_enter_home_selection(0u);
        assert(bb430_page==pages[i]);assert(quiet==old+1);
        if(i==0)assert(bb40_edit_mode==1u&&bb40_edit_stage==7u);
    }
    /* Forward: all five, including Bass, reached in the right order. */
    bb430_home_sel=0;
    for(uint32_t i=1;i<=5u;i++){
        fm1_in.enc_steps[BB40_ENC_SELECT]=1;
        bb430_home_controls();
        assert(bb430_home_sel==i%5u);
        assert(fm1_in.enc_steps[BB40_ENC_SELECT]==0);
    }
    /* Reverse wrap from Sampler goes to Mixer; reverse again to Drums. */
    fm1_in.enc_steps[BB40_ENC_SELECT]=-1;
    bb430_home_controls();assert(bb430_home_sel==4u);
    fm1_in.enc_steps[BB40_ENC_SELECT]=-1;
    bb430_home_controls();assert(bb430_home_sel==3u);
    /* Multiple detents from fourth tile reaches Bass then Synth. */
    fm1_in.enc_steps[BB40_ENC_SELECT]=-2;
    bb430_home_controls();assert(bb430_home_sel==1u);
    /* Invalid legacy state is normalised instead of opening a wrong page. */
    bb430_home_sel=99u;
    fm1_in.enc_steps[BB40_ENC_SELECT]=2;
    bb430_home_controls();assert(bb430_home_sel==2u);
    bb430_page=BB430_PAGE_HOME;
    bb430_enter_home_selection(0u);assert(bb430_page==BB65_PAGE_BASS);
    assert(dirty>0u&&clean>0u);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'home.c';exe=Path(d)/'home';src.write_text(program)
            result=subprocess.run([cc,'-std=c11','-O0','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

    def test_render_selection_matches_navigation_order(self):
        src=source_literal('HOME_UI')
        for needle in ('c0=bb430_home_sel==0u',
                       'c1=bb430_home_sel==1u',
                       'c4=bb430_home_sel==2u',
                       'c2=bb430_home_sel==3u',
                       'c3=bb430_home_sel==4u'):
            self.assertIn(needle,src)
        self.assertIn('bb430_box(px,sy,162,34,72,82',src)
        self.assertIn('bb903_text(px,sy,173,214,"BAT"',src)

    def test_builder_guards_exact_generated_navigation(self):
        src=P.read_text()
        self.assertIn('func(src,HOME_CTRL)!=HOME_NAV.strip()',src)
        self.assertIn('func(src,ENTER)!=HOME_ENTRY.strip()',src)
        self.assertIn("'#define BB430_HOME_ITEMS 4u','#define BB430_HOME_ITEMS 5u'",src)
        self.assertIn("PRODUCT='FM-1_972'",src)
        self.assertIn('BASS SEVENTH VOICE 972',src)
        self.assertIn('build_beta641.py',SCRIPT.read_text())
        self.assertIn('FM1_BBoy_Hardware_Beta641.fwsc',SCRIPT.read_text())

    def test_bass_dsp_sequencer_and_mixer_unchanged_from_beta64(self):
        previous=P.with_name('build_beta64.py')
        if not previous.is_file():
            self.skipTest('Beta64 source not present in isolated regression checkout')
        def take(path,name):
            for n in ast.parse(path.read_text()).body:
                if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in n.targets):
                    return ast.literal_eval(n.value)
            raise AssertionError(name)
        for block in ('BASS_STATE','BASS_HELPERS','BASS_UI','MIXER_UI64'):
            expected=take(previous,block).replace('971','972')
            if block=='BASS_STATE':expected=expected.replace('Beta 6.4:', 'Beta 6.4.1:')
            self.assertEqual(take(P,block),expected,block+' unexpectedly changed')

    def test_builder_import_on_complete_mac_checkout(self):
        root=P.parents[3]
        tool_dir=P.parent
        if not (tool_dir/'build_beta57.py').is_file():
            self.skipTest('requires complete inherited Mac checkout')
        code=("import importlib.util,sys;from pathlib import Path;"
              "d=Path('hardware/ac791n/tools').resolve();sys.path.insert(0,str(d));"
              "s=importlib.util.spec_from_file_location('beta641_smoke',d/'build_beta641.py');"
              "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
              "assert m.PRODUCT=='FM-1_972';"
              "assert m.HOME_CTRL=='static void bb430_home_controls(void)';"
              "assert 'bb430_home_sel==2u' in m.HOME_UI")
        result=subprocess.run(['python3','-c',code],cwd=root,capture_output=True,text=True,timeout=120)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

if __name__=='__main__':unittest.main()
