#!/usr/bin/env python3
"""B-Boy Beta 6.3: adaptive LED scan duty pilot + HOME battery indicator.
Overlay on physically tested Beta 6.2 FM-1_968; no FM, sample or transport changes.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P63=HERE/'build_beta62.py'
if not P63.is_file():raise SystemExit('STOP: require Beta62 source overlay')
spec=importlib.util.spec_from_file_location('bboy_beta62_led_parent',P63)
b63=importlib.util.module_from_spec(spec);spec.loader.exec_module(b63)
b62=b63.b62
b61=b63.b61
b60=b63.b60
b59=b63.b59
b58=b63.b58
b591=b63.b591
base=b63.base
PRODUCT='FM-1_969'
MIN_FREE_APP=b63.MIN_FREE_APP
MAX_RAM_DATA=b63.MAX_RAM_DATA
MAX_RAM_FAST=b63.MAX_RAM_FAST
assert len(PRODUCT)==8
PROMOTE=tuple((old,old.replace('968"','969"')) for old in (
 '"BBOY STARTUP 968"','"SEQ DESKTOP PARITY 968"',
 '"FM PERFORMANCE CHORD ARP 968"','"FM VOICE PRIORITY CLEAR 968"',
 '"FM SIX VOICE SAFE DSP 968"','"FM USER CHORD SIX 968"',
 '"DRUM LANE REC SAFE 968"','"FM SIX VOICE CPU TEST 968"',
 '"FM SIX VOICE PEAK 968"','"FM DIAG LCD IDLE 968"',
 '"FM SIX NOTE CHORD SEQ 968"','"FM OCTAVE LIVE MIDI 968"',
 '"EXT FM PITCH LIVE DR RESIZE 968"','"DR GLO CLEAR UI CLEAN 968"'))

HOME='static void bb430_render_home(uint16_t *px,uint32_t sy)'
NORMAL_LOOP='static void normal_loop(void)'
AUDIO_SERVICE='static __attribute__((noinline,used)) void bb_audio_service(void)'
FM_RENDER=b58.RENDER_SIG

# Both helpers are main-loop only. No IRQs, GPIO configuration, audio callback or
# USB/recovery code changes; scanner preserves the exact 11-column key-map cycle.
STATE=r'''/* B-BOY 6.3: battery and bounded LED scan duty pilot. */
static const char BB64_MARKER[] __attribute__((used))="LED STABILITY BATTERY HOME 969";
static uint16_t bb64_batt_avg;
static uint8_t bb64_batt_valid,bb64_batt_bars;
static uint32_t bb64_batt_next,bb64_scan_start,bb64_scan_frame_us;
static uint8_t bb64_led_dwell_us=40u;
static uint32_t bb64_battery_band(uint32_t v)
{
    /* Hardware-derived ordinal levels, NOT a percentage or charger status.
     * Use thresholds from the supported FM1 battery divider reference. */
    return v>=591u?3u:(v>=561u?2u:(v>=531u?1u:0u));
}
static void bb64_battery_poll(uint32_t now)
{
    int32_t adc;
    uint32_t bars;
    uint8_t first=(uint8_t)!bb64_batt_valid;
    if((int32_t)(now-bb64_batt_next)<0)return;
    bb64_batt_next=now+400000u*FM1_TICKS_PER_US;
    adc=fm1_adc_read(FM1_ADC_BATT);
    if(adc<1 || adc>1023)return; /* no reading -> unknown, not zero */
    if(!bb64_batt_valid){bb64_batt_avg=(uint16_t)adc;bb64_batt_valid=1u;}
    else bb64_batt_avg=(uint16_t)(((uint32_t)bb64_batt_avg*7u+(uint32_t)adc+4u)/8u);
    bars=bb64_battery_band(bb64_batt_avg);
    if(first || bars!=bb64_batt_bars){
        bb64_batt_bars=(uint8_t)bars;
        if(bb430_page==BB430_PAGE_HOME)bb430_mark_page();
    }
    /* Power source and charging state cannot be inferred from ADC voltage. */
}
static uint32_t bb64_led_dwell(uint32_t frame_us)
{
    uint32_t us=(frame_us*40u+425u)/850u;
    /* Maximum +32us per column compared with baseline limits audio overhead. */
    if(us<32u)us=32u;
    if(us>72u)us=72u;
    return us;
}
'''

SCAN=r'''/* Adaptive foreground LED scan: maintain approximately constant perceived
 * brightness as the time between consecutive polls changes during DSP work.
 * This is an ISR-free PILOT, not timer-isolated scanning. Absolute high-load
 * stability will be evaluated on hardware before changing IRQ architecture.
 * Key debounce, encoder frame, recovery scanner and ADC pins are untouched.
 */
static void bb64_input_scan(void)
{
    uint32_t p,now=fm1_ticks(),dt;
    if(bb64_scan_start){
        dt=(now-bb64_scan_start)/FM1_TICKS_PER_US;
        if(dt<200u)dt=200u;
        if(dt>5000u)dt=5000u;
        if(!bb64_scan_frame_us)bb64_scan_frame_us=dt;
        else bb64_scan_frame_us=(bb64_scan_frame_us*3u+dt+2u)/4u;
        bb64_led_dwell_us=(uint8_t)bb64_led_dwell(bb64_scan_frame_us);
    }
    bb64_scan_start=now;
    for(p=0u;p<FM1_NCOL;p++){
        fm1__led_lines(0);
        fm1__sr_word(0xFFFFu^(1u<<p)^(p<2u?1u<<(11u+p):0u));
        fm1__wait(FM1_SETTLE_US);
        fm1_in.raw[p]=(uint8_t)fm1__rows();
        fm1__keys(p);
        fm1__led_lines(fm1_led[p]);
        fm1__wait(bb64_led_dwell_us);
    }
    fm1__led_lines(0);
    fm1__frame();
}
'''

def func(src,sig):return b63.func(src,sig)
def edit(src,sig,old,new,label):return b63.edit(src,sig,old,new,'Beta63 '+label)
def once(src,old,new,label):return b63.once(src,old,new,'Beta63 '+label)

def patch_source(src):
    b63.validate_source(src)
    if PRODUCT in src or 'LED STABILITY BATTERY HOME 969' in src:
        raise SystemExit('STOP: Beta63 duplicate patch')
    # The FM DSP / allocator / sequencing / drums and USB recovery path are
    # protected by exact function-body checks. LED changes touch main-loop
    # polled scan only; battery polls at 2.5 Hz on the idle foreground loop.
    protected=(FM_RENDER,b58.ALLOC_SIG,b58.PRIOR_SIG,b58.AUDIO_STOP,
       AUDIO_SERVICE,b62.CHORD_MAP,b62.CHORD_REC,b62.ARP_TICK,
       b62.SEQ_TICK,b62.DRUM_DISPATCH,b62.STEP,b62.POLY,
       b62.NOTE_PITCH,b62.DR_CLEAR,
       'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
       'static void bb440_half_double(uint32_t tool)',
       'static void bb63_drum_clear_now(uint32_t mode,uint32_t pad)')
    originals={sig:func(src,sig) for sig in protected}
    src=once(src,HOME,STATE.rstrip()+'\n'+SCAN.rstrip()+'\n'+HOME,
             'safe foreground scan and battery-state helpers')
    src=edit(src,NORMAL_LOOP,'        fm1_input_scan();',
             '        bb64_input_scan();', 'replace just main loop scanner')
    src=edit(src,NORMAL_LOOP,'        now=fm1_ticks();',
             '        now=fm1_ticks();\n        bb64_battery_poll(now);',
             'periodic battery ADC poll from foreground')
    # HOME header has space at x118-153 between edition title and BPM.
    # 3 bars are ordinal voltage bands; no unsupported % or charging icon.
    home_anchor='    bb903_text(px,sy,188,9,bb430_seq_running?"PLAY":"STOP",bb430_seq_running?BB_YELLOW:BB_DIM,1);'
    gauge='''    /* BAT: 3 step battery voltage gauge, unknown displays two dashes. */
    bb903_rect(px,sy,120,11,30,1,BB_DIM);
    bb903_rect(px,sy,120,20,30,1,BB_DIM);
    bb903_rect(px,sy,120,11,1,10,BB_DIM);
    bb903_rect(px,sy,150,13,2,6,BB_DIM);
    if(!bb64_batt_valid)bb903_text(px,sy,125,12,"--",BB_WHITE,1);
    else for(uint32_t bi=0u;bi<3u;bi++)
        bb903_rect(px,sy,123+(int32_t)bi*9,14,6,5,
                   bi<bb64_batt_bars?(bb64_batt_bars<=1u?BB_YELLOW:BB_GREEN):BB430_DARK);
'''
    src=edit(src,HOME,home_anchor,home_anchor+'\n'+gauge.rstrip(),
             'battery-voltage gauge on HOME without BPM overlap')
    for old,new in PROMOTE:src=once(src,old,new,'promote feature identity')
    identities=src.count('FM-1_968')
    if identities<1 or PRODUCT in src:raise SystemExit('STOP: Beta63 inherited product identity')
    src=src.replace('FM-1_968',PRODUCT)
    if src.count(PRODUCT)!=identities:raise SystemExit('STOP: incomplete Beta63 product rename')
    for sig,saved in originals.items():
        if func(src,sig)!=saved:
            raise SystemExit('STOP: protected audio / sequencer / drum path modified '+sig)
    validate_source(src)
    return src

def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: stale Beta63 feature tag '+new)
    for token in ('"LED STABILITY BATTERY HOME 969"','static void bb64_input_scan(void)',
       'fm1__keys(p);','fm1__frame();','bb64_input_scan();',
       'bb64_battery_poll(now);','FM1_ADC_BATT',
       'bb64_battery_band(bb64_batt_avg)', 'bb903_rect(px,sy,120,11,30,1,BB_DIM)',
       'bb430_page==BB430_PAGE_HOME)bb430_mark_page();',
       '"FM 6 NOTES"','"CLEAR PAD"','"CLEAR KIT"',
       '"VPEK"','"HPEK"','"FMUS"'):
        if token not in src:raise SystemExit('STOP: Beta63 missing '+token)
    normal=func(src,NORMAL_LOOP)
    if 'fm1_input_scan();' in normal or normal.count('bb64_input_scan();')!=1 or normal.count('bb64_battery_poll(now);')!=1:
        raise SystemExit('STOP: Beta63 scan/ADC main-loop path not isolated')
    if 'fm1_timer5' in src or 'fm1_irq_attach' in src:
        raise SystemExit('STOP: Beta63 must not introduce unsafe IRQ architecture')
    if 'FM-1_968' in src or PRODUCT not in src:raise SystemExit('STOP: product marker mismatch')
    b591.require_current_lcd_guard(src)

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta63():
    hashes=_previous_materialise()  # prior official stock and bank gates first
    path=base.GEN/'bboy_beta43.c';src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest();return hashes
base.SEED['materialise_beta43']=materialise_beta63
_original_build=base.SEED['build_app']
code=_original_build.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_968':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_968')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta63 inherited product-link gate mismatch')
i,j=hits[0]
if j is None:const[i]=b'FM-1_969'
else:
    a=list(const[i]);a[j]=b'FM-1_969';const[i]=tuple(a)
newcode=code.replace(co_consts=tuple(const))
if(newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
   newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta63 changed inherited link-check opcodes')
fn=FunctionType(newcode,_original_build.__globals__,_original_build.__name__,
                _original_build.__defaults__,_original_build.__closure__)
fn.__kwdefaults__=_original_build.__kwdefaults__;base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: expected pinned official V15 FM-1 firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross-toolchain unavailable')
    app,meta=base.SEED['build_app']()
    app=b63.fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for tag in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if tag not in core:raise SystemExit('STOP: inherited FM DSP saturating guard changed')
    if b59.b56.b54._verified54 is None or app.count(b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: 128-preset FM bank corrupted')
    if len(b59.b56.b53._encoded53)!=16:raise SystemExit('STOP: 16-drum sample bank count changed')
    for x in b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum encoded payload '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: A/B/C sample payload '+x['letter'])
    for voice in b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory preset content corrupted')
    tags=(b'BBOY STARTUP 969',b'SEQ DESKTOP PARITY 969',
      b'FM PERFORMANCE CHORD ARP 969',b'FM VOICE PRIORITY CLEAR 969',
      b'FM SIX VOICE SAFE DSP 969',b'FM USER CHORD SIX 969',
      b'DRUM LANE REC SAFE 969',b'FM SIX VOICE CPU TEST 969',
      b'FM SIX VOICE PEAK 969',b'FM DIAG LCD IDLE 969',
      b'FM SIX NOTE CHORD SEQ 969',b'FM OCTAVE LIVE MIDI 969',
      b'EXT FM PITCH LIVE DR RESIZE 969',b'DR GLO CLEAR UI CLEAN 969',b'LED STABILITY BATTERY HOME 969',b'FM FACTORY 128 VOICES 958',
      b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:raise SystemExit('STOP: feature marker absent/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_969',b'IDENTITY FM-1_969'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked app identity missing '+repr(tag))
    if app.count(b'FM-1_969')!=2 or b'FM-1_968' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: linked app identity or boot mailbox unsafe')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: app reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: static RAM or fast RAM budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta63.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta63_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: boot/flash preflight rejected')
    report=[
     'B-BOY BETA 6.3 -- BOUNDED LED DUTY PILOT + HOME BATTERY GAUGE',
     '='*74,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
     f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
     f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
     f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
     f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
     f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
     f'SLOOP HAL: {meta["sloop_commit"]}',
     'EXTENDED CHORD: Beta61B six-note algorithm unchanged',
     'ARP: high-root notes included, UP/DOWN order sorted by actual MIDI pitches',
     'SEQ: real MIDI pitch recorded for all 6 FM slots, preserved by clear/undo/quantize/length',
     'DRUM TOOLS: HALF / DOUBLE / CLEAR KIT / CLEAR PAD unchanged',
     'LED: foreground 11-column key scan with capped 32..72us pulse compensation',
     'BATTERY: PB1 ADC channel 3, four ordinal states unknown/0..3, no charge status',
     'LIMITATION: LED timing remains foreground/polled; ISR timing fix not yet implemented',
     'RETAINED: six-voice FM DSP, 16 drums, sampler, VPEK/HPEK/FMUS, recovery',
     'CAUTION: adaptive LED dwell and battery gauge NOT YET HARDWARE VERIFIED',
     'CANDIDATE ONLY: independent firmware/report audit REQUIRED before flashing',
    ]
    (base.BUILD/'Beta63_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta63_Build_Report.txt + Beta63_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
