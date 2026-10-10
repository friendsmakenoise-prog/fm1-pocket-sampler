#!/usr/bin/env python3
'''B-Boy Beta 6.3.1: per-pad drum level and bottom-right battery gauge.

Conservative follow-up to hardware-tested 6.3, FM-1_969. The existing
foreground scanner remains unchanged: the unsuccessful LED duty pilot is NOT
advertised as a fix. TIMER5/IRQ LED work is a separate risk-gated experiment.
'''
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta63.py'
if not PARENT.is_file():raise SystemExit('STOP: Beta 6.3 parent builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta63_pad_parent',PARENT)
b63=importlib.util.module_from_spec(spec);spec.loader.exec_module(b63)
base=b63.base
PRODUCT='FM-1_970'
MIN_FREE_APP=b63.MIN_FREE_APP
MAX_RAM_DATA=b63.MAX_RAM_DATA
MAX_RAM_FAST=b63.MAX_RAM_FAST
assert len(PRODUCT)==8
PROMOTE=tuple((old,old.replace('969"','970"')) for old in (
 '"BBOY STARTUP 969"','"SEQ DESKTOP PARITY 969"',
 '"FM PERFORMANCE CHORD ARP 969"','"FM VOICE PRIORITY CLEAR 969"',
 '"FM SIX VOICE SAFE DSP 969"','"FM USER CHORD SIX 969"',
 '"DRUM LANE REC SAFE 969"','"FM SIX VOICE CPU TEST 969"',
 '"FM SIX VOICE PEAK 969"','"FM DIAG LCD IDLE 969"',
 '"FM SIX NOTE CHORD SEQ 969"','"FM OCTAVE LIVE MIDI 969"',
 '"EXT FM PITCH LIVE DR RESIZE 969"','"DR GLO CLEAR UI CLEAN 969"'))
HOME=b63.HOME
DRUM_UI='static void bb52_render(uint16_t *px,uint32_t sy)'
SEQ_CTL='static void bb430_seq_controls(uint32_t notes)'
SAMPLE_MIX='static int32_t bb_sample_mix_one(int32_t synth)'
SAMPLER_MIX='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'

# New per-pad absolute gain, independent from stored hit velocity. Q8 gains
# are calculated ONLY on knob movements; sample loop adds one 32-bit multiply.
# All sixteen pads start at unity. No persistence until the save-system phase.
PAD_GLOBALS=r'''/* 6.3.1: sixteen pad levels independent from hit velocity. */
static const char BB631_MARKER[] __attribute__((used))="DR PAD LEVEL BAT RIGHT 970";
_Static_assert(BB_SAMPLE_PAD_COUNT==16u,"pad level map must cover 16 real drum voices");
static uint8_t bb631_pad_level[BB_SAMPLE_PAD_COUNT]={
    100u,100u,100u,100u,100u,100u,100u,100u,
    100u,100u,100u,100u,100u,100u,100u,100u};
static uint16_t bb631_pad_gain_q8[BB_SAMPLE_PAD_COUNT]={
    256u,256u,256u,256u,256u,256u,256u,256u,
    256u,256u,256u,256u,256u,256u,256u,256u};
static void bb631_set_pad_level(uint32_t pad,int32_t delta)
{
    int32_t next;
    if(pad>=BB_SAMPLE_PAD_COUNT || !delta)return;
    next=(int32_t)bb631_pad_level[pad]+delta*2;
    if(next<0)next=0;
    if(next>100)next=100;
    bb631_pad_level[pad]=(uint8_t)next;
    bb631_pad_gain_q8[pad]=(uint16_t)(((uint32_t)next*256u+50u)/100u);
}
'''
GAIN_EXPR='''        /* Separate kit balance from recorded per-hit velocity. */
        gain_q15=(int32_t)(((uint32_t)gain_q15*
                     (uint32_t)bb631_pad_gain_q8[pad]+128u)>>8);
'''
K4_OVERRIDE='''        if(t==BB430_TRACK_DR){
            bb631_set_pad_level((uint32_t)bb52_selected_pad,k4);
            bb431_seq_mark(BB440_INFO_MASK);
        }else if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_gate_nudge(k4);'''
BATTERY_RENDER='''    /* Lower-right status zone is reserved for a future five-item HOME grid. */
    bb903_text(px,sy,173,214,"BAT",BB_DIM,1);
    bb903_rect(px,sy,196,212,30,1,BB_DIM);
    bb903_rect(px,sy,196,223,30,1,BB_DIM);
    bb903_rect(px,sy,196,212,1,12,BB_DIM);
    bb903_rect(px,sy,226,215,3,6,BB_DIM);
    if(!bb64_batt_valid)bb903_text(px,sy,201,214,"--",BB_WHITE,1);
    else for(uint32_t bi=0u;bi<3u;bi++)
        bb903_rect(px,sy,199+(int32_t)bi*9,215,6,6,
                   bi<bb64_batt_bars?(bb64_batt_bars<=1u?BB_YELLOW:BB_GREEN):BB430_DARK);
'''
OLD_BATTERY_RENDER='''    /* BAT: 3 step battery voltage gauge, unknown displays two dashes. */
    bb903_rect(px,sy,120,11,30,1,BB_DIM);
    bb903_rect(px,sy,120,20,30,1,BB_DIM);
    bb903_rect(px,sy,120,11,1,10,BB_DIM);
    bb903_rect(px,sy,150,13,2,6,BB_DIM);
    if(!bb64_batt_valid)bb903_text(px,sy,125,12,"--",BB_WHITE,1);
    else for(uint32_t bi=0u;bi<3u;bi++)
        bb903_rect(px,sy,123+(int32_t)bi*9,14,6,5,
                   bi<bb64_batt_bars?(bb64_batt_bars<=1u?BB_YELLOW:BB_GREEN):BB430_DARK);
'''

def func(src,sig):return b63.func(src,sig)
def edit(src,sig,old,new,label):return b63.edit(src,sig,old,new,'Beta631 '+label)
def once(src,old,new,label):return b63.once(src,old,new,'Beta631 '+label)

def patch_source(src):
    b63.validate_source(src)
    if PRODUCT in src or 'DR PAD LEVEL BAT RIGHT 970' in src:
        raise SystemExit('STOP: Beta631 duplicate')
    # Guard every logical engine, sequence, navigation and scan body except
    # the SINGLE intentional drum mixer/encoder/render changes.
    protected=(b63.FM_RENDER,b63.b58.ALLOC_SIG,b63.b58.PRIOR_SIG,
        b63.b58.AUDIO_STOP,b63.AUDIO_SERVICE,b63.NORMAL_LOOP,
        'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
        b63.b62.CHORD_MAP,b63.b62.CHORD_REC,b63.b62.ARP_TICK,
        b63.b62.SEQ_TICK,b63.b62.DRUM_DISPATCH,
        b63.b62.STEP,b63.b62.POLY,b63.b62.NOTE_PITCH,
        b63.b62.DR_CLEAR,'static void bb63_drum_clear_now(uint32_t mode,uint32_t pad)',
        'static void bb64_input_scan(void)','static void bb64_battery_poll(uint32_t now)',
        'static void bb440_half_double(uint32_t tool)')
    saved={sig:func(src,sig) for sig in protected}
    mix_before=func(src,SAMPLE_MIX)
    ctl_before=func(src,SEQ_CTL)
    ui_before=func(src,DRUM_UI)
    home_before=func(src,HOME)
    src=once(src,SAMPLE_MIX,PAD_GLOBALS.rstrip()+'\n'+SAMPLE_MIX,
             'declare drum-level state before sample audio mixer')
    src=edit(src,SAMPLE_MIX,
        '        gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 127);',
        '        gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 127);\n'+GAIN_EXPR.rstrip(),
        'scale audio by pad gain after event velocity and fade')
    src=edit(src,SEQ_CTL,
        'if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_gate_nudge(k4);',
        K4_OVERRIDE,'K4 adjusts selected drum pad while preserving FM/nondrum velocity')
    src=edit(src,DRUM_UI,
        'bb40_num3(sw,bb52_swing[p]);bb40_num3(vel,bb440_entry_velocity);',
        'bb40_num3(sw,bb52_swing[p]);bb40_num3(vel,bb631_pad_level[p]);',
        'display selected pad level')
    src=edit(src,DRUM_UI,'"VEL",BB_DIM,1','"LVL",BB_DIM,1','live level label')
    src=edit(src,DRUM_UI,'"K1 BAR K2 STEP K3 BPM K4 VEL"',
        '"K1 BAR K2 STEP K3 BPM K4 LVL"',
        'K4 legend')
    src=edit(src,HOME,OLD_BATTERY_RENDER.rstrip(),BATTERY_RENDER.rstrip(),
        'move battery icon from HOME top row to bottom-right')
    for old,new in PROMOTE:src=once(src,old,new,'promote feature marker')
    src=once(src,'"LED STABILITY BATTERY HOME 969"',
             '"LED STABILITY BATTERY HOME 970"','promote preserved LED pilot')
    count=src.count('FM-1_969')
    if count<1 or PRODUCT in src:raise SystemExit('STOP: 6.3 product identity missing')
    src=src.replace('FM-1_969',PRODUCT)
    if src.count(PRODUCT)!=count:raise SystemExit('STOP: incomplete product identity')
    for sig,old in saved.items():
        if func(src,sig)!=old:raise SystemExit('STOP: protected engine/scan/controls changed '+sig)
    mix=func(src,SAMPLE_MIX)
    if mix.count('bb631_pad_gain_q8[pad]')!=1 or mix.count('bb52_pad_velocity[pad]')!=1:
        raise SystemExit('STOP: pad and dynamic velocity not combined exactly once')
    for sig,old in ((SAMPLE_MIX,mix_before),(SEQ_CTL,ctl_before),(DRUM_UI,ui_before),(HOME,home_before)):
        if func(src,sig)==old:raise SystemExit('STOP: expected scoped function unchanged '+sig)
    validate_source(src)
    return src

def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: stale feature tag '+old)
    for token in ('"DR PAD LEVEL BAT RIGHT 970"',
       '"LED STABILITY BATTERY HOME 970"',
       'bb631_pad_gain_q8[pad]','bb631_pad_level[p]',
       'bb631_set_pad_level((uint32_t)bb52_selected_pad,k4);',
       '"LVL",BB_DIM,1','"K1 BAR K2 STEP K3 BPM K4 LVL"',
       'bb903_rect(px,sy,196,212,30,1,BB_DIM)',
       'bb64_input_scan();','bb64_battery_poll(now);',
       'bb63_apply_drum_clear(tick);','"FM 6 NOTES"',
       '"CLEAR PAD"','"CLEAR KIT"','"VPEK"','"HPEK"','"FMUS"'):
        if token not in src:raise SystemExit('STOP: Beta631 missing '+token)
    if 'bb903_rect(px,sy,120,11,30,1,BB_DIM)' in src:
        raise SystemExit('STOP: old top-right battery drawing survived')
    if src.count('DR PAD LEVEL BAT RIGHT 970')!=1:
        raise SystemExit('STOP: feature marker duplicate')
    if 'FM-1_969' in src or PRODUCT not in src:
        raise SystemExit('STOP: product identity mismatch')
    b63.b591.require_current_lcd_guard(src)

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta631():
    hashes=_previous_materialise()
    path=base.GEN/'bboy_beta43.c'
    src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta631
_original_build=base.SEED['build_app']
co=_original_build.__code__;const=list(co.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_969':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_969')
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: inherited link-check identity not found exactly once')
i,j=hits[0]
if j is None:const[i]=b'FM-1_970'
else:
    a=list(const[i]);a[j]=b'FM-1_970';const[i]=tuple(a)
nc=co.replace(co_consts=tuple(const))
if nc.co_code!=co.co_code or nc.co_names!=co.co_names or nc.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: inherited link-check instructions changed')
fn=FunctionType(nc,_original_build.__globals__,_original_build.__name__,
                _original_build.__defaults__,_original_build.__closure__)
fn.__kwdefaults__=_original_build.__kwdefaults__
base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: expected pinned official FM-1 V15 stock firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross-compiler unavailable')
    app,meta=base.SEED['build_app']()
    app=b63.b63.fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for tag in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if tag not in core:raise SystemExit('STOP: inherited six-voice FM arithmetic guard changed')
    if b63.b59.b56.b54._verified54 is None or app.count(b63.b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: 128 preset FM bank unexpectedly modified')
    if len(b63.b59.b56.b53._encoded53)!=16:
        raise SystemExit('STOP: drum sample bank size changed')
    for x in b63.b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum sample payload modified '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: A/B/C sample payload modified '+x['letter'])
    for v in b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: preset voice bytes altered')
    tags=(b'BBOY STARTUP 970',b'SEQ DESKTOP PARITY 970',
      b'FM PERFORMANCE CHORD ARP 970',b'FM VOICE PRIORITY CLEAR 970',
      b'FM SIX VOICE SAFE DSP 970',b'FM USER CHORD SIX 970',
      b'DRUM LANE REC SAFE 970',b'FM SIX VOICE CPU TEST 970',
      b'FM SIX VOICE PEAK 970',b'FM DIAG LCD IDLE 970',
      b'FM SIX NOTE CHORD SEQ 970',b'FM OCTAVE LIVE MIDI 970',
      b'EXT FM PITCH LIVE DR RESIZE 970',b'DR GLO CLEAR UI CLEAN 970',
      b'LED STABILITY BATTERY HOME 970',b'DR PAD LEVEL BAT RIGHT 970',
      b'FM FACTORY 128 VOICES 958',b'FM MONO SEQ RULES 957',
      b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:raise SystemExit('STOP: linked feature marker absent or repeated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_970',b'IDENTITY FM-1_970'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked product identity incomplete '+repr(tag))
    if app.count(b'FM-1_970')!=2 or b'FM-1_969' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: linked app or boot mailbox identity invalid')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: application reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: RAM allocation exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta631.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
       capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta631_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: boot / flash preflight rejected')
    report=['B-BOY BETA 6.3.1 -- DRUM PAD LEVEL / BATTERY POSITION',
      '='*64,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
      f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
      f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
      f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
      f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
      f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
      f'SLOOP HAL: {meta["sloop_commit"]}',
      'DRUM: K4 adjusts 0-100% selected pad level; audio gain after per-hit velocity',
      'DRUM: 16 separate balances; all default 100%; no persistence yet',
      'BATTERY: existing ordinal voltage gauge moved to HOME lower-right',
      'LED: Beta63 adaptive foreground duty retained UNCHANGED, flicker not fixed',
      'RETAINED: drum GLO half/double/clear, six-voice FM, sampler, recovery',
      'CAUTION: pad gains and layout NOT YET HARDWARE VERIFIED',
      'CANDIDATE ONLY: independent audit mandatory BEFORE FLASH']
    (base.BUILD/'Beta631_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta631_Build_Report.txt + Beta631_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
