"""Beta 5.9.1 idle-LCD diagnostic refresh source and regression checks.

Tests never flash hardware. Synthetic & real historical-source fixtures run
using the exact earlier Beta58/59 AST fixtures; no toolchain is needed.
"""
from __future__ import annotations
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
import test_beta58_six_voice_cpu as t58
import test_beta59_voice_peaks as t59

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/build_beta591.py'
UI_SERVICE='static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)'


def extract():
    old=t59.get_source59()
    class Fake59:
        func=staticmethod(t58.func)
        edit=staticmethod(t58.edit)
        validate_source=staticmethod(old['validate_source'])
    for field in ('PERF_RENDER','PERF_CONTROLS'):
        setattr(Fake59,field,old[field])
    tree=ast.parse(SCRIPT.read_text())
    ns={'b59':Fake59,'b58':old['b58']}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in {'PRODUCT','LCD_SNAPSHOT','PROMOTE','PERF_RENDER',
                                      'PERF_CONTROLS','AUDIO_SERVICE','UI_SERVICE'}:
                exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(SCRIPT),'exec'),ns)
    fns={'func','once','patch_source','validate_source','require_current_lcd_guard'}
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in fns]
    assert {n.name for n in nodes}==fns
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(SCRIPT),'exec'),ns)
    return ns


def fixture(real=False):
    prior=t59.get_source59()['patch_source'](t59.prior_source(real=real))
    if UI_SERVICE in prior:raise AssertionError('fixture already defines LCD UI service')
    # Beta 4.3.2+ service is cooperative, non-blocking, with V5.4 tick rebase.
    # Recreate its characteristic safety gates rather than the obsolete
    # pre-4.3.2 wait-for-idle rule.
    prior+='\n'+UI_SERVICE+'''\n{
    uint32_t now=fm1_ticks(),strip,bit,buf;
    (void)notes;
    if (!bb903_due(now)) return;
    bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */
    if (bb903_prepared) {
        bit=1u<<bb903_prepared_strip;
        if (!bb903_lcd_ready()) return;
        lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);
        bb903_dma_buf=bb903_prepared_buf;bb903_prepared=0u;bb_audio_service(); return;
    }
    if (!bb903_dirty_mask) return;
    if(bb40_cursor_dirty)bb903_mark(BB903_STATUS_MASK);
    strip=bb903_first_dirty();
    if(lcd_busy) buf=bb903_dma_buf^1u;else buf=bb903_next_buf;
    bb903_render_strip(strip,buf);
    bb903_prepared=1u;
}
'''
    # Miniature Beta58/59 fixture has a shortened performance-control body.
    # Real generated C already contains this K1/encoder page-dirty line.
    perf='static void bb49_perf_controls(void)'
    a,b=t58.bounds(prior,perf)
    ctl=prior[a:b]
    if 'if(k1||k2||k3||k4||pre)bb430_mark_page();' not in ctl:
        prior=prior[:b-1]+'    if(k1||k2||k3||k4||pre)bb430_mark_page();\n'+prior[b-1:]
    return prior


class Beta591IdleLCDTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns=extract()
        cls.old=fixture()
        cls.new=cls.ns['patch_source'](cls.old)

    def test_source_promoted_and_single_new_marker(self):
        self.assertIn('FM-1_964',self.new)
        self.assertNotIn('FM-1_963',self.new)
        self.assertEqual(self.new.count('"FM DIAG LCD IDLE 964"'),1)
        self.ns['validate_source'](self.new)

    def test_audio_and_lcd_dma_service_unchanged_byte_for_byte(self):
        self.assertEqual(t58.func(self.old,self.ns['AUDIO_SERVICE']),
                         t58.func(self.new,self.ns['AUDIO_SERVICE']))
        self.assertEqual(t58.func(self.old,UI_SERVICE),t58.func(self.new,UI_SERVICE))
        self.assertIn('bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */',
                      t58.func(self.new,UI_SERVICE))
        self.assertNotIn('if (notes || !bb40_audio_idle() || !bb903_due(now)) return;',
                         t58.func(self.new,UI_SERVICE))

    def test_exact_six_voice_renderer_allocator_and_sequencer_preserved(self):
        ns59=t59.get_source59()
        for sig in ns59['PROTECTED']:
            self.assertEqual(t58.func(self.old,sig),t58.func(self.new,sig),sig)
        self.assertEqual(t58.func(self.old,ns59['RENDER_SIG']),
                         t58.func(self.new,ns59['RENDER_SIG']))

    def test_perf_controls_only_invalidate_bottom_status_strip(self):
        ctrl=t58.func(self.new,self.ns['PERF_CONTROLS'])
        self.assertIn('bb903_mark(BB903_STATUS_MASK);',ctrl)
        self.assertNotIn('bb903_mark_full();',ctrl)
        for s in ('bb591_drawn_active!=bb59_peak_active',
                  'bb591_drawn_held!=bb59_peak_held',
                  'bb591_drawn_us!=bb_fm_peak_us'):
            self.assertIn(s,ctrl)
        self.assertEqual(ctrl.count('bb903_mark(BB903_STATUS_MASK);'),1)
        self.assertIn('bb55_key[j]<27u || bb_msfa_voice_active(bb55_voice[j])',ctrl)
        self.assertIn('!(bb903_dirty_mask&BB903_STATUS_MASK)',ctrl)
        self.assertIn('!(bb903_prepared && bb903_prepared_strip==9u)',ctrl)

    def test_footer_acknowledges_only_when_rendered_strip_nine(self):
        ui=t58.func(self.new,self.ns['PERF_RENDER'])
        self.assertIn('if(sy==9u*BB903_STRIP_H)',ui)
        for s in ('bb591_drawn_active=bb59_peak_active;',
                  'bb591_drawn_held=bb59_peak_held;',
                  'bb591_drawn_us=bb_fm_peak_us;'):
            self.assertIn(s,ui)

    def test_only_two_ui_functions_and_display_state_change(self):
        reverted=self.new
        for sig in (self.ns['PERF_RENDER'],self.ns['PERF_CONTROLS']):
            a,b=t58.bounds(reverted,sig)
            reverted=reverted[:a]+t58.func(self.old,sig)+reverted[b:]
        reverted=reverted.replace(self.ns['LCD_SNAPSHOT'].rstrip()+'\n','',1)
        for old,new in self.ns['PROMOTE']:
            reverted=reverted.replace(new,old)
        reverted=reverted.replace('FM-1_964','FM-1_963')
        self.assertEqual(reverted,self.old)

    def test_reapply_rejected(self):
        with self.assertRaises(SystemExit):self.ns['patch_source'](self.new)

    def test_missing_current_nonblocking_lcd_guard_rejected(self):
        for old,replacement in [
            ('if (!bb903_lcd_ready()) return;','/* missing ready gate */'),
            ('bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */',
             '/* missing 54 tick rebase */'),
            ('bb_audio_service(); return;','return;'),
        ]:
            bad=self.old.replace(old,replacement)
            with self.subTest(old=old),self.assertRaises(SystemExit):
                self.ns['patch_source'](bad)

    def test_real_guard_no_longer_matches_obsolete_beta40_rule(self):
        self.assertNotIn('if (notes || !bb40_audio_idle() || !bb903_due(now)) return;',
                         t58.func(self.old,UI_SERVICE))
        self.ns['require_current_lcd_guard'](self.old)

    def test_real_mac_source_fragments_if_available(self):
        if not t58.old_fragments():self.skipTest('full Beta55 historical C source lives on user Mac')
        upgraded=self.ns['patch_source'](fixture(real=True))
        self.assertIn('bb591_drawn_active!=bb59_peak_active',upgraded)

    def test_native_C_changed_peak_requests_one_idle_footer_redraw(self):
        cc=shutil.which('cc') or shutil.which('clang')
        if not cc:self.skipTest('native C compiler unavailable')
        state=self.ns['LCD_SNAPSHOT']
        code='''#include <stdint.h>
#include <assert.h>
'''+state+'''
#define BB903_STATUS_MASK 0x200u
#define BB903_STRIP_H 24u
#define BB55_POLY_VOICES 6u
static volatile uint8_t bb59_peak_active,bb59_peak_held;
static volatile uint32_t bb_fm_peak_us;
static uint16_t bb903_dirty_mask;
static uint8_t bb903_prepared,bb903_prepared_strip;
static uint32_t fm1_notes,active_voices;
static uint32_t calls;
static uint8_t keys[BB55_POLY_VOICES]={255,255,255,255,255,255};
static void bb903_mark(uint16_t x){bb903_dirty_mask|=x;}
static int bb40_audio_idle(void){return 1;}
static void perf_control(void){
    uint32_t j;
    uint8_t quiet=(uint8_t)(!fm1_notes && bb40_audio_idle());
    for(j=0u;quiet && j<BB55_POLY_VOICES;j++)
        if(keys[j]<27u || (active_voices&(1u<<j)))quiet=0u;
    if(quiet && (bb591_drawn_active!=bb59_peak_active ||
       bb591_drawn_held!=bb59_peak_held ||
       bb591_drawn_us!=bb_fm_peak_us) &&
       !(bb903_dirty_mask&BB903_STATUS_MASK) &&
       !(bb903_prepared && bb903_prepared_strip==9u))
        bb903_mark(BB903_STATUS_MASK);
}
static void render(uint32_t sy){
    if(sy==9u*BB903_STRIP_H){
        bb591_drawn_active=bb59_peak_active;
        bb591_drawn_held=bb59_peak_held;
        bb591_drawn_us=bb_fm_peak_us;
    }
}
static void service(void){
    if(bb903_prepared){bb903_prepared=0;calls++;return;}
    if(bb903_dirty_mask&BB903_STATUS_MASK){
        bb903_dirty_mask=0;render(9u*BB903_STRIP_H);
        bb903_prepared=1;bb903_prepared_strip=9;
    }
}
int main(void){
    perf_control();assert(bb903_dirty_mask==BB903_STATUS_MASK);
    perf_control();assert(bb903_dirty_mask==BB903_STATUS_MASK);
    service();assert(bb903_prepared==1);
    bb59_peak_held=6;bb59_peak_active=6;bb_fm_peak_us=3341;
    perf_control();assert(bb903_dirty_mask==0); /* do not cancel DMA */
    service();assert(calls==1);
    fm1_notes=0x3fu;active_voices=0x3fu;
    perf_control();assert(!bb903_dirty_mask); /* keys/envelopes active */
    fm1_notes=0;perf_control();assert(!bb903_dirty_mask); /* tails */
    active_voices=0;perf_control();assert(bb903_dirty_mask==BB903_STATUS_MASK);
    service();service();assert(calls==2);
    perf_control();assert(!bb903_dirty_mask);
    bb_fm_peak_us=3500;perf_control();assert(bb903_dirty_mask==BB903_STATUS_MASK);
    service();service();assert(calls==3);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'test.c';out=Path(tmp)/'test';src.write_text(code)
            comp=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',str(src),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(comp.returncode,0,comp.stdout+comp.stderr)
            run=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)


if __name__=='__main__':unittest.main()
