#!/usr/bin/env python3
'''B-Boy hardware Beta 5.9 -- six-FM-voice diagnostics only.

Extends user-tested Beta5.8 (FM-1_962) with VPEK (maximum active sounding
voice envelopes) and HPEK (maximum assigned/held pitches). FMUS is the
existing peak microsecond audio-half renderer, reset together on K1 mode turn.
No voice allocator, DSP mathematics, sampler/drum, sequence, bank, boot,
recovery, storage or flash-region modifications.
'''
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P58=HERE/'build_beta58.py'
if not P58.is_file():raise SystemExit('STOP: tested Beta58 build overlay missing')
spec=importlib.util.spec_from_file_location('bboy_beta58_diag_baseline',P58)
b58=importlib.util.module_from_spec(spec);spec.loader.exec_module(b58)
b56=b58.b56
base=b58.base
PRODUCT='FM-1_963'
MIN_FREE_APP=b58.MIN_FREE_APP
MAX_RAM_DATA=b58.MAX_RAM_DATA
MAX_RAM_FAST=b58.MAX_RAM_FAST
if len(PRODUCT)!=8:raise SystemExit('STOP: Beta59 identity must be 8 chars')

# Counter stores only -- no additional voices, DSP buffers or heap usage.
# VPEK counts active envelopes (including tails). HPEK counts the distinct
# pitches assigned to six *held* FM key slots, disambiguating lingering tails.
# Both are sampled once per 64-frame block, not per output sample.
PEAK_HELPER=r'''/* Beta 5.9: independent six-voice telemetry, not a DSP processor. */
static const char BB59_MARKER[] __attribute__((used))="FM SIX VOICE PEAK 963";
static volatile uint8_t bb59_peak_active,bb59_peak_held;
static inline void bb59_track_voice_peaks(uint32_t active)
{
    uint32_t j,held=0u;
    if(active>BB55_POLY_VOICES)active=BB55_POLY_VOICES;
    if(active>(uint32_t)bb59_peak_active)bb59_peak_active=(uint8_t)active;
    for(j=0u;j<BB55_POLY_VOICES;j++)if(bb55_key[j]<27u)++held;
    if(held>(uint32_t)bb59_peak_held)bb59_peak_held=(uint8_t)held;
}
'''

PROMOTE=(
 ('"BBOY STARTUP 962"','"BBOY STARTUP 963"'),
 ('"SEQ DESKTOP PARITY 962"','"SEQ DESKTOP PARITY 963"'),
 ('"FM PERFORMANCE CHORD ARP 962"','"FM PERFORMANCE CHORD ARP 963"'),
 ('"FM VOICE PRIORITY CLEAR 962"','"FM VOICE PRIORITY CLEAR 963"'),
 ('"FM SIX VOICE SAFE DSP 962"','"FM SIX VOICE SAFE DSP 963"'),
 ('"FM USER CHORD FOUR 962"','"FM USER CHORD FOUR 963"'),
 ('"DRUM LANE REC SAFE 962"','"DRUM LANE REC SAFE 963"'),
 ('"FM SIX VOICE CPU TEST 962"','"FM SIX VOICE CPU TEST 963"'),
)
RENDER_SIG=b58.RENDER_SIG
ALLOC_SIG=b58.ALLOC_SIG
OFF_SIG=b58.OFF_SIG
PRIOR_SIG=b58.PRIOR_SIG
AUDIO_STOP=b58.AUDIO_STOP
PERF_RENDER=b58.PERF_RENDER
PERF_CONTROLS=b58.PERF_CONTROLS
PROTECTED=(ALLOC_SIG,OFF_SIG,PRIOR_SIG,AUDIO_STOP,b58.DRUM_CLEAR,
           b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,b58.FM_REC,
           b58.CHORD_SIG,'static __attribute__((noinline,used)) void bb_audio_service(void)')


def once(src,old,new,label):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta59 {label}: anchor count {n}, expected 1')
    return src.replace(old,new,1)


def func(src,sig):
    return b58.func(src,sig)


def edit(src,sig,old,new,label):
    return b58.edit(src,sig,old,new,'Beta59 '+label)


def patch_source(src):
    b58.validate_source(src)  # Full inherited source contract FIRST.
    if 'FM SIX VOICE PEAK 963' in src or PRODUCT in src:
        raise SystemExit('STOP: Beta59 already patched')
    old_functions={s:func(src,s) for s in PROTECTED}
    if 'bb_fm_peak_us=0u;' not in func(src,PERF_CONTROLS):
        raise SystemExit('STOP: Beta58 existing FMUS reset missing')
    # Insert before the actual renderer definition, not a forward declaration.
    begin,_=b56.definition_bounds(src,RENDER_SIG)
    src=src[:begin]+PEAK_HELPER+'\n'+src[begin:]
    src=edit(src,RENDER_SIG,
       '               (uint32_t)bb_msfa_voice_active(&bb58_voice6);',
       '               (uint32_t)bb_msfa_voice_active(&bb58_voice6);\n'
       '        bb59_track_voice_peaks(active);',
       'capture true peak six-voice engine activity each 64-frame render block')
    # Keep the original FMUS measurement/reset intact, add counters to the
    # SAME gesture; user releases keys, waits for tails, then turns K1 to reset.
    src=edit(src,PERF_CONTROLS,
       'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb_fm_peak_us=0u;',
       'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb_fm_peak_us=0u;'
       'bb59_peak_active=0u;bb59_peak_held=0u;',
       'atomic-in-foreground K1 peak-counter reset')
    src=edit(src,PERF_RENDER,
       '    bb903_text(px,sy,8u,220u,"POLY6 CHORD4 SEQ2",BB_DIM,1);',
       '''    {
        char ap[2],hp[2];
        uint32_t av=(uint32_t)bb59_peak_active,hv=(uint32_t)bb59_peak_held;
        if(av>BB55_POLY_VOICES)av=BB55_POLY_VOICES;
        if(hv>BB55_POLY_VOICES)hv=BB55_POLY_VOICES;
        ap[0]=(char)('0'+av);ap[1]=0;
        hp[0]=(char)('0'+hv);hp[1]=0;
        bb903_text(px,sy,8u,220u,"VPEK",BB_GREEN,1);
        bb903_text(px,sy,47u,220u,ap,BB_WHITE,1);
        bb903_text(px,sy,75u,220u,"HPEK",BB_GREEN,1);
        bb903_text(px,sy,114u,220u,hp,BB_WHITE,1);
    }''',
       'two separate voice peaks on performance footer')
    src=edit(src,PERF_RENDER,
       'bb903_text(px,sy,134u,220u,"FMUS",BB_GREEN,1);',
       'bb903_text(px,sy,144u,220u,"FMUS",BB_GREEN,1);',
       'fit three metrics on 240px LCD')
    src=edit(src,PERF_RENDER,
       'bb903_text(px,sy,178u,220u,peak,BB_GREEN,1);',
       'bb903_text(px,sy,185u,220u,peak,BB_GREEN,1);',
       'FMUS digits on 240px LCD')
    # Identity-only promotions. Preserve original factory 128 VMEM marker.
    for old,new in PROMOTE:src=once(src,old,new,'feature identity')
    n=src.count('FM-1_962')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: Beta59 source identity baseline missing')
    src=src.replace('FM-1_962',PRODUCT)
    if src.count(PRODUCT)!=n or 'FM-1_962' in src:
        raise SystemExit('STOP: Beta59 identity mismatch')
    for sig,prior in old_functions.items():
        if func(src,sig)!=prior:
            raise SystemExit('STOP: Beta59 unexpectedly changed protected C function '+sig)
    validate_source(src)
    return src


def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:
            raise SystemExit('STOP: Beta59 missing promoted tag '+new)
    if src.count('"FM SIX VOICE PEAK 963"')!=1 or 'FM-1_962' in src or src.count(PRODUCT)<1:
        raise SystemExit('STOP: Beta59 diagnostic marker or product identity invalid')
    if src.count('static volatile uint8_t bb59_peak_active,bb59_peak_held;')!=1:
        raise SystemExit('STOP: duplicate/missing peak memory counters')
    helper=func(src,'static inline void bb59_track_voice_peaks(uint32_t active)')
    for key in ('if(active>BB55_POLY_VOICES)active=BB55_POLY_VOICES;',
                'if(active>(uint32_t)bb59_peak_active)bb59_peak_active=(uint8_t)active;',
                'if(bb55_key[j]<27u)++held;',
                'if(held>(uint32_t)bb59_peak_held)bb59_peak_held=(uint8_t)held;'):
        if helper.count(key)!=1:raise SystemExit('STOP: Beta59 peak count missing '+key)
    renderer=func(src,RENDER_SIG)
    if renderer.count('bb59_track_voice_peaks(active);')!=1:
        raise SystemExit('STOP: Beta59 not wired to six-voice renderer')
    if renderer.index('bb59_track_voice_peaks(active);')>renderer.index('for(i=0u;i<BB_MSFA_N;i++,pos++)'):
        raise SystemExit('STOP: Beta59 meter must run once per 64-frame block')
    for route in ('bb58_voice5,bb58_block5','bb58_voice6,bb58_block6',
                  'bb53_gain_i32((int32_t)sum,3u)', 's=bb_sample_mix_one(s);',
                  's=bb440_click_mix_one(s);','s=bb_chop_mix_one(s);',
                  's=bb40_preview_mix_one(s);','out[2u*pos+1u]=s;'):
        if renderer.count(route)!=1:raise SystemExit('STOP: six-voice or five-bus path modified '+route)
    ctrl=func(src,PERF_CONTROLS)
    if ctrl.count('bb_fm_peak_us=0u;bb59_peak_active=0u;bb59_peak_held=0u;')!=1:
        raise SystemExit('STOP: peaks cannot be reset together')
    ui=func(src,PERF_RENDER)
    for key in ('"VPEK"','"HPEK"','"FMUS"','uint32_t us=bb_fm_peak_us;',
                'uint32_t av=(uint32_t)bb59_peak_active,hv=(uint32_t)bb59_peak_held;',
                'bb903_text(px,sy,185u,220u,peak,BB_GREEN,1);'):
        if ui.count(key)!=1:raise SystemExit('STOP: Beta59 LCD diagnostics missing '+key)
    if '#define BB55_POLY_VOICES 6u' not in src or '"128 PRESETS - 6 VOICE FM"' not in src:
        raise SystemExit('STOP: Beta59 six-voice baseline missing')
    # Explicit semantic guards against Beta57 record regression.
    take=func(src,b58.DRUM_TAKE);wait=func(src,b58.DRUM_WAIT)
    if 'if(track==BB430_TRACK_DR)bb57_clear_selected_drum();' not in take or \
       'if(track==BB430_TRACK_DR)bb57_clear_selected_drum();' not in wait:
        raise SystemExit('STOP: Beta59 lost selected drum lane Replace behavior')
    if 'bb56_four_lowest(bb49_chord_pool(physical))' not in func(src,b58.CHORD_SIG):
        raise SystemExit('STOP: Beta59 4-voice chord altered')
    if 'bb49_two_lowest(bb49_chord_pool(physical))' not in func(src,b58.FM_REC):
        raise SystemExit('STOP: Beta59 2-note FM sequence altered')


_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta59():
    hashes=_previous_materialise() # complete Beta58 inherited source and bank checks
    path=base.GEN/'bboy_beta43.c'
    src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta59

# Modify only the linked expected product ID in the inherited gate, not its
# opcode sequence or its checks for flash/RAM/stock resources.
_original_build=base.SEED['build_app']
code=_original_build.__code__;co=list(code.co_consts);hits=[]
for i,v in enumerate(co):
    if type(v) is bytes and v==b'FM-1_962':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_962')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta59 inherited link identity gate missing')
i,j=hits[0]
if j is None:co[i]=b'FM-1_963'
else:
    vv=list(co[i]);vv[j]=b'FM-1_963';co[i]=tuple(vv)
newcode=code.replace(co_consts=tuple(co))
if (newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
    newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta59 changed inherited linker instructions')
fn=FunctionType(newcode,_original_build.__globals__,_original_build.__name__,
                _original_build.__defaults__,_original_build.__closure__)
fn.__kwdefaults__=_original_build.__kwdefaults__
base.SEED['build_app']=fn


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: Beta59 pinned official V15 stock firmware mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Beta59 pinned JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    validate_source(src)
    for t in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if t not in core:raise SystemExit('STOP: Beta59 inherited FM saturation guard missing '+t)
    if b56.b54._verified54 is None or app.count(b56.b54._verified54)!=1:
        raise SystemExit('STOP: Beta59 original 128-voice VMEM bank absent or changed')
    if len(b56.b53._encoded53)!=16:
        raise SystemExit('STOP: Beta59 original 16-drum kit invalid')
    for x in b56.b53._encoded53:
        if app.count(x['coded'])!=1:
            raise SystemExit('STOP: Beta59 original drum sound missing '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:
            raise SystemExit('STOP: Beta59 original sampler loop missing '+x['letter'])
    for voice in b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: Beta59 original FM voice changed')
    tags=(
        b'BBOY STARTUP 963',b'SEQ DESKTOP PARITY 963',
        b'FM PERFORMANCE CHORD ARP 963',b'FM VOICE PRIORITY CLEAR 963',
        b'FM SIX VOICE SAFE DSP 963',b'FM USER CHORD FOUR 963',
        b'DRUM LANE REC SAFE 963',b'FM SIX VOICE CPU TEST 963',
        b'FM SIX VOICE PEAK 963',b'FM FACTORY 128 VOICES 958',
        b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',
        b'MIXER REAL FIVE BUS 956',
    )
    for tag in tags:
        if app.count(tag)!=1:
            raise SystemExit('STOP: Beta59 linked source/data marker lost '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_963',b'IDENTITY FM-1_963'):
        if app.count(tag)!=1:raise SystemExit('STOP: Beta59 linked ID wrong '+repr(tag))
    if app.count(b'FM-1_963')!=2 or b'FM-1_962' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: Beta59 old firmware ID or unsafe recovery mailbox')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:
        raise SystemExit(f'STOP: Beta59 insufficient app reserve {free} B')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: Beta59 static RAM/fastcode budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta59.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta59_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta59 flash boot protection preflight FAILED')
    report=[
       'B-BOY BETA 5.9 -- SIX-VOICE VPEK / HPEK / FMUS DIAGNOSTICS',
       '='*66,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
       f'Package SHA256: {info["package_sha256"]}',
       f'Package bytes: {len(pkg)}',
       f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
       f'Free app tail: {free}',
       f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
       f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
       f'Entry point: 0x{meta["entry"]:08X}',
       f'Stock SHA256: {info["stock_sha256"]}',
       f'SLOOP HAL: {meta["sloop_commit"]}',
       'VPEK: maximum sounding six-operator FM voice envelopes (release tails count)',
       'HPEK: maximum simultaneously assigned/held FM pitches (tails do not count)',
       'FMUS: inherited measured peak us per 256-frame audio half',
       'RESET: turn K1 MODE from SYNTH PERFORMANCE after all releases complete',
       'AUDIO DSP: six-voice Beta58 allocator/mixer unchanged except 64-frame stats',
       'PRESERVED: 4-note USER chord, 2-note FM sequence, 16 DR pads, A/B/C, 128 presets',
       'CANDIDATE ONLY: independent hardware package audit required BEFORE FLASH',
    ]
    (base.BUILD/'Beta59_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('Upload .fwsc, Beta59_Build_Report.txt, Beta59_Preflight.txt BEFORE flashing')

if __name__=='__main__':main()
