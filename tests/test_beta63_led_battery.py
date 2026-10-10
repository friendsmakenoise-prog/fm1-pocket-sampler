"""Beta6.3: native foreground-scanner, battery & source-order regression."""
import ast
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/tools/build_beta63.py'
SCRIPT=ROOT/'scripts/build-hardware-beta63-macos.sh'

def raw(name):
    tree=ast.parse(P.read_text())
    for n in tree.body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError('missing '+name)

def native(src):
    cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
    if not cc:raise unittest.SkipTest('native C compiler unavailable')
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'a.c';o=Path(td)/'a';p.write_text(src)
        c=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-variable',str(p),'-o',str(o)],capture_output=True,text=True)
        if c.returncode:raise AssertionError('NATIVE C COMPILE:\n'+c.stderr)
        r=subprocess.run([str(o)],capture_output=True,text=True)
        if r.returncode:raise AssertionError('NATIVE C TEST:\n'+r.stdout+'\n'+r.stderr)

class Beta63Tests(unittest.TestCase):
    def test_native_battery_and_scan(self):
        code=r'''#include <stdint.h>
#include <assert.h>
#define FM1_TICKS_PER_US 24u
#define FM1_ADC_BATT 3u
#define FM1_NCOL 11u
#define FM1_SETTLE_US 10u
#define BB430_PAGE_HOME 0u
static uint8_t bb430_page=BB430_PAGE_HOME;
static uint32_t tick,redraw,scan_frames,scanned,led_seen,adc_reads;
static int32_t next_adc=600;
static uint8_t fm1_led[FM1_NCOL];
static struct {uint8_t raw[FM1_NCOL];} fm1_in;
static uint32_t fm1_ticks(void){return tick;}
static void bb430_mark_page(void){redraw++;}
static int32_t fm1_adc_read(uint32_t channel){assert(channel==FM1_ADC_BATT);adc_reads++;return next_adc;}
static void fm1__led_lines(uint32_t mask){(void)mask;}
static void fm1__sr_word(uint32_t word){(void)word;scanned++;}
static void fm1__wait(uint32_t us){tick+=us*FM1_TICKS_PER_US;}
static uint32_t fm1__rows(void){return 2u;}
static void fm1__keys(uint32_t col){assert(col<FM1_NCOL);led_seen++;}
static void fm1__frame(void){scan_frames++;}
'''+raw('STATE')+'\n'+raw('SCAN')+r'''
int main(void){
 assert(bb64_battery_band(500)==0u);
 assert(bb64_battery_band(530)==0u);
 assert(bb64_battery_band(531)==1u);
 assert(bb64_battery_band(560)==1u);
 assert(bb64_battery_band(561)==2u);
 assert(bb64_battery_band(590)==2u);
 assert(bb64_battery_band(591)==3u);
 assert(bb64_battery_band(700)==3u);
 assert(bb64_led_dwell(100u)==32u);
 assert(bb64_led_dwell(850u)==40u);
 assert(bb64_led_dwell(5000u)==72u);
 bb64_battery_poll(tick);
 assert(bb64_batt_valid==1u && bb64_batt_bars==3u && redraw==1u && adc_reads==1u);
 bb64_battery_poll(tick);
 assert(adc_reads==1u);
 tick=400000u*FM1_TICKS_PER_US;
 next_adc=-1;bb64_battery_poll(tick);
 assert(adc_reads==2u && bb64_batt_bars==3u && redraw==1u);
 tick=800000u*FM1_TICKS_PER_US;
 next_adc=320;bb64_battery_poll(tick);
 assert(adc_reads==3u && bb64_batt_avg<600u && bb64_batt_avg>320u);
 bb64_input_scan();
 assert(scanned==11u && led_seen==11u && scan_frames==1u);
 assert(bb64_led_dwell_us>=32u && bb64_led_dwell_us<=72u);
 tick+=(uint32_t)3000u*FM1_TICKS_PER_US;
 bb64_input_scan();
 assert(scanned==22u && scan_frames==2u);
 assert(bb64_led_dwell_us>=40u && bb64_led_dwell_us<=72u);
 return 0;
}
'''
        native(code)

    def test_builder_isolated_changes(self):
        s=P.read_text()
        for token in ('b63.validate_source(src)','b591.require_current_lcd_guard(src)',
           'FM_RENDER,b58.ALLOC_SIG,b58.PRIOR_SIG,b58.AUDIO_STOP',
           'b62.SEQ_TICK,b62.DRUM_DISPATCH,b62.STEP,b62.POLY',
           'if func(src,sig)!=saved:',
           "src=edit(src,NORMAL_LOOP,'        fm1_input_scan();'",
           "'        bb64_input_scan();'",
           'src=once(src,HOME,STATE.rstrip()',
           'bb64_battery_poll(now);','bb430_render_home',
           'base.base.patch_stock_fwsc(raw,app,PRODUCT)',
           'fix_legacy_poly_caption(app)',
           "b'LED STABILITY BATTERY HOME 969'",
           'app.count(b\'FM-1_969\')!=2'):
            self.assertIn(token,s)
        self.assertLess(s.index('src=once(src,HOME,STATE.rstrip()'),s.index('src=edit(src,HOME,home_anchor'))
        self.assertIn('build_beta63.py',SCRIPT.read_text())
        self.assertNotIn('fm1_timer5_start',raw('SCAN'))
        self.assertNotIn('fm1_irq_',raw('SCAN'))
        self.assertIn('fm1__frame();',raw('SCAN'))
        self.assertIn('fm1__keys(p);',raw('SCAN'))

    def test_home_battery_geometry(self):
        s=P.read_text()
        self.assertIn('bi<bb64_batt_bars?',s)
        self.assertIn('bb903_rect(px,sy,120,11,30,1,BB_DIM)',s)
        self.assertIn('if(!bb64_batt_valid)bb903_text(px,sy,125,12,"--"',s)
        self.assertNotIn('CHARGING',raw('STATE'))
        self.assertNotIn('PERCENT',raw('STATE'))

    def test_battery_first_sample_forces_refresh(self):
        self.assertIn('uint8_t first=(uint8_t)!bb64_batt_valid;',raw('STATE'))
        self.assertIn('if(first || bars!=bb64_batt_bars)',raw('STATE'))
        self.assertIn('400000u*FM1_TICKS_PER_US',raw('STATE'))
        self.assertIn('bb64_batt_avg*7u',raw('STATE'))

if __name__=='__main__':unittest.main()
