#!/usr/bin/env python3
"""FM-1 B-Boy Beta 5.8: six-voice POLY CPU pilot on hardware-tested Beta 5.7.

Pilot ONLY: live POLY can use six independent 6-op envelopes. USER CHORD stays
four, FM sequencing stays two per event. Reuse the proven DSP kernel, mixer,
stock boot/recovery, banks, transport and all prior integrity checks.
FMUS on SYNTH PERFORMANCE shows peak audio-half render time in microseconds.
No effect engines, sample persistence or changes to flash partition geometry.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P57=HERE/'build_beta57.py'
if not P57.is_file():raise SystemExit('STOP: Beta5.7 hardware-proven source missing')
spec=importlib.util.spec_from_file_location('bboy_beta57_six_voice_baseline',P57)
b57=importlib.util.module_from_spec(spec);spec.loader.exec_module(b57)
b56=b57.b56
base=b57.base
PRODUCT='FM-1_962'
MIN_FREE_APP=b56.MIN_FREE_APP
MAX_RAM_DATA=b56.MAX_RAM_DATA
MAX_RAM_FAST=b56.MAX_RAM_FAST
if len(PRODUCT)!=8:raise SystemExit('STOP: 5.8 identity must be 8 bytes')

# Only two extra static FM voices + two 64-frame scratch arrays. Existing
# four states and exact 128 factory patch bytes remain untouched.
ADDITIONAL_VOICES=r'''/* B-Boy 5.8: POLY SIX pilot. Every voice owns its own 6-op envelope. */
static const char BB58_MARKER[] __attribute__((used))="FM SIX VOICE CPU TEST 962";
static bb_msfa_voice_t bb58_voice5,bb58_voice6;
static int32_t bb58_block5[BB_MSFA_N],bb58_block6[BB_MSFA_N];
'''

PROMOTE=(
 ('"BBOY STARTUP 961"','"BBOY STARTUP 962"'),
 ('"SEQ DESKTOP PARITY 961"','"SEQ DESKTOP PARITY 962"'),
 ('"FM PERFORMANCE CHORD ARP 961"','"FM PERFORMANCE CHORD ARP 962"'),
 ('"FM VOICE PRIORITY CLEAR 961"','"FM VOICE PRIORITY CLEAR 962"'),
 ('"FM FOUR VOICE SAFE DSP 961"','"FM SIX VOICE SAFE DSP 962"'),
 ('"FM USER CHORD FOUR 961"','"FM USER CHORD FOUR 962"'),
 ('"DRUM LANE REC SAFE 961"','"DRUM LANE REC SAFE 962"'),
)

RENDER_SIG='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
ALLOC_SIG='static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)'
OFF_SIG='static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)'
PRIOR_SIG='static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced)'
AUDIO_STOP='static __attribute__((noinline,used)) void bb_audio_stop(void)'
PERF_RENDER='static void bb49_render_perf(uint16_t *px,uint32_t sy)'
PERF_CONTROLS='static void bb49_perf_controls(void)'
CHORD_SIG='static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)'
DRUM_CLEAR='static void bb440_clear_track(uint32_t track)'
DRUM_TAKE='static void bb440_begin_take(uint32_t now)'
DRUM_WAIT='static void bb440_handle_key_event(uint32_t event)'
FM_REC='static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)'
DRUM_DISPATCH='static void bb52_dispatch_tick(uint32_t tick)'

def once(src,old,new,label):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta58 {label} anchor count {n} != 1')
    return src.replace(old,new,1)

def func(src,sig):
    return b56._c_function(src,sig)

def edit(src,sig,old,new,label):
    return b56.edit_c_function(src,sig,old,new,'5.8 '+label)

def patch_source(src:str)->str:
    """Fail-closed exact overlay of the Beta57 generated C source."""
    b57.validate_source(src)  # prior safety/source invariants FIRST
    if 'FM SIX VOICE CPU TEST 962' in src or PRODUCT in src:
        raise SystemExit('STOP: Beta58 source already patched')
    # Snapshot all important routing/recording functions that may NOT change.
    keep={s:func(src,s) for s in (DRUM_CLEAR,DRUM_TAKE,DRUM_WAIT,
                                    FM_REC,DRUM_DISPATCH,CHORD_SIG)}
    saved_allocator=func(src,ALLOC_SIG)
    saved_off=func(src,OFF_SIG)
    saved_priority=func(src,PRIOR_SIG)
    if '#define BB55_POLY_VOICES 4u' not in src or \
       'static bb_msfa_voice_t bb55_voice3,bb55_voice4;' not in src:
        raise SystemExit('STOP: four-voice source baseline is not intact')
    # Leave old voice state layout stable; add exactly two envelopes/scratch blocks.
    src=once(src,'static int32_t bb55_block3[BB_MSFA_N],bb55_block4[BB_MSFA_N];',
        'static int32_t bb55_block3[BB_MSFA_N],bb55_block4[BB_MSFA_N];\n'+ADDITIONAL_VOICES.strip(),
        'additional static voice state')
    src=once(src,'#define BB55_POLY_VOICES 4u','#define BB55_POLY_VOICES 6u',
        'voice count')
    src=once(src,'bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u};',
        'bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u,255u,255u};',
        'voice sentinel initialisation')
    src=once(src,'&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4\n',
        '&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4,\n'
        '    &bb58_voice5,&bb58_voice6\n',
        'six-slot oscillator/envelope pointer table')
    # The existing allocator/release routines already iterate the bounded
    # BB55_POLY_VOICES limit; retain them byte-identically.
    src=edit(src,AUDIO_STOP,
        '    for (i=0u;i<sizeof(bb55_voice4);i++) ((uint8_t *)&bb55_voice4)[i]=0u;',
        '    for (i=0u;i<sizeof(bb55_voice4);i++) ((uint8_t *)&bb55_voice4)[i]=0u;\n'
        '    for (i=0u;i<sizeof(bb58_voice5);i++) ((uint8_t *)&bb58_voice5)[i]=0u;\n'
        '    for (i=0u;i<sizeof(bb58_voice6);i++) ((uint8_t *)&bb58_voice6)[i]=0u;',
        'clear extra FM envelopes on shutdown/recovery')
    # For a 256-frame audio half, serially render all six independent 64-frame
    # voices through the proven DSP. Preserve every non-FM bus unchanged.
    src=edit(src,RENDER_SIG,
        '''        if(bb_msfa_voice_active(&bb55_voice4))bb_msfa_voice_compute(&bb55_voice4,bb55_block4);
        else for(i=0u;i<BB_MSFA_N;i++)bb55_block4[i]=0;''',
        '''        if(bb_msfa_voice_active(&bb55_voice4))bb_msfa_voice_compute(&bb55_voice4,bb55_block4);
        else for(i=0u;i<BB_MSFA_N;i++)bb55_block4[i]=0;
        if(bb_msfa_voice_active(&bb58_voice5))bb_msfa_voice_compute(&bb58_voice5,bb58_block5);
        else for(i=0u;i<BB_MSFA_N;i++)bb58_block5[i]=0;
        if(bb_msfa_voice_active(&bb58_voice6))bb_msfa_voice_compute(&bb58_voice6,bb58_block6);
        else for(i=0u;i<BB_MSFA_N;i++)bb58_block6[i]=0;''',
        'render two additional MSFA blocks')
    src=edit(src,RENDER_SIG,
        '               (uint32_t)bb_msfa_voice_active(&bb55_voice4);',
        '               (uint32_t)bb_msfa_voice_active(&bb55_voice4)+\n'
        '               (uint32_t)bb_msfa_voice_active(&bb58_voice5)+\n'
        '               (uint32_t)bb_msfa_voice_active(&bb58_voice6);',
        'count six active voice envelopes')
    src=edit(src,RENDER_SIG,
        '                bb55_block4[i]>>BB_MSFA_OUTPUT_SHIFT};',
        '                bb55_block4[i]>>BB_MSFA_OUTPUT_SHIFT,\n'
        '                bb58_block5[i]>>BB_MSFA_OUTPUT_SHIFT,\n'
        '                bb58_block6[i]>>BB_MSFA_OUTPUT_SHIFT};',
        'sum six voice signals')
    src=edit(src,RENDER_SIG,
        '            else if(active>=4u)sum=sum/2;',
        '            else if(active==4u)sum=sum/2;\n'
        '            else if(active==5u)sum=(sum*2)/5;\n'
        '            else if(active>=6u)sum=sum/3;',
        'bounded five/six voice headroom')
    # Measured render time already collected by bb_audio_service: reuse
    # bb_fm_peak_us; no new audio-thread work or interrupts. Reset by
    # changing K1 MODE on the performance screen between measurements.
    src=edit(src,PERF_CONTROLS,
        'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();',
        'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb_fm_peak_us=0u;',
        'reset CPU peak with K1 mode change')
    src=edit(src,PERF_RENDER,
        '    bb903_text(px,sy,8u,220u,"CHORD 4 VOICE / SEQ REC 2",BB_DIM,1);',
        '''    {
        /* FMUS = peak microseconds for one 256-frame half, threshold 5805 us. */
        uint32_t us=bb_fm_peak_us;
        char peak[5];
        if(us>9999u)us=9999u;
        peak[0]=(char)('0'+(us/1000u)%10u);
        peak[1]=(char)('0'+(us/100u)%10u);
        peak[2]=(char)('0'+(us/10u)%10u);
        peak[3]=(char)('0'+us%10u);peak[4]=0;
        bb903_text(px,sy,8u,220u,"POLY6 CHORD4 SEQ2",BB_DIM,1);
        bb903_text(px,sy,134u,220u,"FMUS",BB_GREEN,1);
        bb903_text(px,sy,178u,220u,peak,BB_GREEN,1);
    }''',
        'on-screen peak render time')
    src=edit(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
        '"128 PRESETS - 4 VOICE FM"',
        '"128 PRESETS - 6 VOICE FM"',
        'synth-page six voice limit caption')
    for old,new in PROMOTE:src=once(src,old,new,'feature marker identity')
    n=src.count('FM-1_961')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: Beta58 malformed inherited product ID')
    src=src.replace('FM-1_961',PRODUCT)
    if src.count(PRODUCT)!=n or 'FM-1_961' in src:
        raise SystemExit('STOP: incomplete Beta58 product ID promotion')
    # Only permitted modifications: voice globals/renderer, shutdown voice
    # cleanup, performance metering/caption. Everything else identical.
    for sig,old in keep.items():
        if func(src,sig)!=old:raise SystemExit('STOP: Beta58 changed protected route '+sig)
    if (func(src,ALLOC_SIG)!=saved_allocator or func(src,OFF_SIG)!=saved_off or
        func(src,PRIOR_SIG)!=saved_priority):
        raise SystemExit('STOP: Beta58 changed voice allocation/release/priority bodies')
    validate_source(src)
    return src


def validate_source(src:str)->None:
    markers=(
       '"BBOY STARTUP 962"','"SEQ DESKTOP PARITY 962"',
       '"FM PERFORMANCE CHORD ARP 962"','"FM VOICE PRIORITY CLEAR 962"',
       '"FM SIX VOICE SAFE DSP 962"','"FM USER CHORD FOUR 962"',
       '"DRUM LANE REC SAFE 962"','"FM SIX VOICE CPU TEST 962"',
       '"FM FACTORY 128 VOICES 958"','"BB01 SIXTEEN DRUMS 956"',
       '"MIXER REAL FIVE BUS 956"','#define BB55_POLY_VOICES 6u',
       'static bb_msfa_voice_t bb58_voice5,bb58_voice6;',
       'static int32_t bb58_block5[BB_MSFA_N],bb58_block6[BB_MSFA_N];',
       'bb55_key[BB55_POLY_VOICES]={255u,255u,255u,255u,255u,255u};',
       '"128 PRESETS - 6 VOICE FM"','"POLY6 CHORD4 SEQ2"',
    )
    for x in markers:
        if src.count(x)!=1:
            raise SystemExit(f'STOP: Beta58 source feature marker {x}: count {src.count(x)}')
    if src.count(PRODUCT)<1 or 'FM-1_961' in src:
        raise SystemExit('STOP: Beta58 product ID wrong')
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:
            raise SystemExit('STOP: Beta58 marker promotion incomplete '+new)
    render=func(src,RENDER_SIG)
    route=(
        'bb53_gain_i32((int32_t)sum,3u)',
        's=bb_sample_mix_one(s);',
        's=bb440_click_mix_one(s);',
        's=bb_chop_mix_one(s);',
        's=bb40_preview_mix_one(s);',
        's=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
        's=bb_clip24(s);',
    )
    if any(render.count(x)!=1 for x in route) or \
       [render.index(x) for x in route] != sorted(render.index(x) for x in route):
        raise SystemExit('STOP: Beta58 full five-bus mixer was lost/reordered')
    for s in ('bb58_voice5,bb58_block5','bb58_voice6,bb58_block6',
              'bb58_block5[i]>>BB_MSFA_OUTPUT_SHIFT',
              'bb58_block6[i]>>BB_MSFA_OUTPUT_SHIFT',
              'else if(active>=6u)sum=sum/3;',
              'BB_MONO_XFADE_SAMPLES - i','if(handoff)bb_fm_commit_pending();',
              'out[2u*pos]=s;','out[2u*pos+1u]=s;'):
        if render.count(s)!=1:
            raise SystemExit('STOP: Beta58 voice/mixer continuity missing '+s)
    allocator=func(src,ALLOC_SIG)
    priority=func(src,PRIOR_SIG)
    alloff=func(src,OFF_SIG)
    for s in ('pick=BB55_POLY_VOICES','pick==BB55_POLY_VOICES','bb55_voice[pick]',
              'bb55_key[pick]'):
        if s not in allocator:raise SystemExit('STOP: Beta58 lost voice allocator '+s)
    if 'count<=BB55_POLY_VOICES' not in priority or \
       'filled>=BB55_POLY_VOICES' not in priority or \
       'i<BB55_POLY_VOICES' not in alloff:
        raise SystemExit('STOP: Beta58 six-voice priorities/releases not bounded')
    if 'bb58_voice5' not in func(src,AUDIO_STOP) or 'bb58_voice6' not in func(src,AUDIO_STOP):
        raise SystemExit('STOP: Beta58 extra voices not reset on audio stop')
    if 'bb49_two_lowest(bb49_chord_pool(physical))' not in func(src,FM_REC):
        raise SystemExit('STOP: Beta58 changed two-note sequencer recording')
    if 'bb56_four_lowest(bb49_chord_pool(physical))' not in func(src,CHORD_SIG):
        raise SystemExit('STOP: Beta58 changed four-note USER chord mode')
    if 'bb_fm_peak_us=0u;' not in func(src,PERF_CONTROLS) or \
       'uint32_t us=bb_fm_peak_us;' not in func(src,PERF_RENDER):
        raise SystemExit('STOP: Beta58 FMUS telemetry not connected')
    if 'if(track==BB430_TRACK_DR)bb57_clear_selected_drum();' not in func(src,DRUM_TAKE) or \
       'if(track==BB430_TRACK_DR)bb57_clear_selected_drum();' not in func(src,DRUM_WAIT) or \
       'if(track==BB430_TRACK_DR)bb52_clear_all();' not in func(src,DRUM_CLEAR):
        raise SystemExit('STOP: Beta58 reintroduced DRUM Replace bug')

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta58():
    hashes=_previous_materialise() # ALL prior source/bank/stock gates before edits
    main=base.GEN/'bboy_beta43.c'
    src=patch_source(main.read_text());main.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(main.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta58

# Change only the expected linked identity bytes of the inherited validator.
_orig_build=base.SEED['build_app']
code=_orig_build.__code__;co=list(code.co_consts);hits=[]
for i,v in enumerate(co):
    if type(v) is bytes and v==b'FM-1_961':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_961')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta58 inherited linked identity gate missing')
i,j=hits[0]
if j is None:co[i]=b'FM-1_962'
else:
    tmp=list(co[i]);tmp[j]=b'FM-1_962';co[i]=tuple(tmp)
newcode=code.replace(co_consts=tuple(co))
if newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or newcode.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: Beta58 inherited linked validator instructions modified')
fn=FunctionType(newcode,_orig_build.__globals__,_orig_build.__name__,_orig_build.__defaults__,_orig_build.__closure__)
fn.__kwdefaults__=_orig_build.__kwdefaults__
base.SEED['build_app']=fn


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: Beta58 official pinned V15 stock hash mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Beta58 pinned JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    validate_source(src)
    for x in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if x not in core:raise SystemExit('STOP: Beta58 inherited signed DSP guard missing '+x)
    if b56.b54._verified54 is None or app.count(b56.b54._verified54)!=1:
        raise SystemExit('STOP: Beta58 original 128-voice bank absent or modified')
    if len(b56.b53._encoded53)!=16:
        raise SystemExit('STOP: Beta58 inherited 16-drum bank invalid')
    for x in b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: Beta58 encoded drum changed '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: Beta58 original A/B/C source loop changed '+x['letter'])
    for voice in b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: Beta58 inherited factory voice modified')
    for x in (
        b'BBOY STARTUP 962',b'SEQ DESKTOP PARITY 962',
        b'FM PERFORMANCE CHORD ARP 962',b'FM VOICE PRIORITY CLEAR 962',
        b'FM SIX VOICE SAFE DSP 962',b'FM USER CHORD FOUR 962',
        b'DRUM LANE REC SAFE 962',b'FM SIX VOICE CPU TEST 962',
        b'FM FACTORY 128 VOICES 958',b'FM MONO SEQ RULES 957',
        b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956',
    ):
        if app.count(x)!=1:raise SystemExit('STOP: Beta58 linked marker absent/duplicate '+repr(x))
    for x in (b'BETA 4.3.2 FM-1_962',b'IDENTITY FM-1_962'):
        if app.count(x)!=1:raise SystemExit('STOP: Beta58 linked product identity missing '+repr(x))
    if app.count(b'FM-1_962')!=2 or b'FM-1_961' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: Beta58 stale/unsafe ROM identity')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: Beta58 low app reserve {free} bytes')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: Beta58 RAM resource guard exceeded')
    firmware,details=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta58.fwsc';out.write_bytes(firmware)
    check=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                         capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta58_Preflight.txt').write_text(check.stdout)
    if check.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta58 protected boot/recovery preflight rejected')
    report=[
      'FM-1 B-BOY HARDWARE BETA 5.8 -- EXPERIMENTAL SIX FM VOICES',
      '='*70,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
      f'Package SHA256: {details["package_sha256"]}',
      f'Package bytes: {len(firmware)}',
      f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
      f'Free app tail: {free}',
      f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
      f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
      f'Entry point: 0x{meta["entry"]:08X}',
      f'Stock SHA256: {details["stock_sha256"]}',
      f'SLOOP HAL: {meta["sloop_commit"]}',
      'LIVE FM POLY: six independent six-operator msfa voices (EXPERIMENTAL)',
      'VOICE STATE: +2 static envelopes and +2 x 64-frame scratch blocks',
      'SUMMING: bounded 64-bit accumulation, 5/6 voice headroom, 24-bit clamp',
      'CPU TELEMETRY: FMUS peak us/256 frames on SYNTH PERFORMANCE, K1 mode resets peak',
      'LIMIT: USER CHORD max four notes; FM sequencer stays max two notes per step',
      'RETAINED: Beta57 selected-lane DR Replace, full 5-bus mixer and drum kit',
      'RETAINED: original 128 FM presets, A/B/C loops, FM DSP overflow guards',
      'EXPERIMENTAL: 6-voice CPU budget NOT verified on AC791N; no new FX',
      'CANDIDATE ONLY: independent firmware+report audit required BEFORE FLASH',
    ]
    (base.BUILD/'Beta58_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(check.stdout);print('Candidate:',out)
    print('Upload FWSC + Beta58_Build_Report.txt + Beta58_Preflight.txt BEFORE flashing.')

if __name__=='__main__':main()
