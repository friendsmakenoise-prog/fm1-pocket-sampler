#!/usr/bin/env python3
'''B-Boy Beta 6.5 -- playable sustained bassline presets and live-sustain probe.

Strict overlay on successfully JieLi-compiled Beta 6.4.3 (FM-1_974).
The 6 FM voices, sampler, drum engine, UI DMA and boot path are protected.
The 6.5 binary MUST be cross-compiled on Mac and independently audited.
'''
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta643.py'
if not PARENT.is_file():raise SystemExit('STOP: require tested Beta643 builder source')
spec=importlib.util.spec_from_file_location('bboy_beta643_sustain_parent',PARENT)
b643=importlib.util.module_from_spec(spec);spec.loader.exec_module(b643)
base=b643.base
PRODUCT='FM-1_975'
MAX_RAM_DATA=b643.MAX_RAM_DATA
MAX_RAM_FAST=b643.MAX_RAM_FAST
MIN_FREE_APP=b643.MIN_FREE_APP
assert len(PRODUCT)==8
BASS_PATCH='static void bb65_patch(uint8_t patch[155])'
BASS_NOTE='static void bb65_note_on(uint32_t physical)'
BASS_DIAG='static void bb65_diag_refresh(uint32_t now)'
BASS_INIT='static void bb65_init(void)'
BASS_RENDER='static void bb65_render(uint16_t *px,uint32_t sy)'
FM_RENDER=b643.FM_RENDER

# Key design rule: operator 6 is ALWAYS an audible fundamental carrier with
# a strong, nonzero EG level 3 (VCED index +6), and release level 4 zero (+7).
# Some patches add other carriers; Rubber / Acid / Slap use algorithm 31 (index
# 30, an FM stack via op0->op1) for changing upper harmonics above the solid
# fundamental. The synth remains six-operator MSFA, mono and independent.
BASSLINE_PATCH=r'''static void bb65_patch(uint8_t patch[155])
{
    uint32_t i,op,q;
    for(i=0u;i<155u;i++)patch[i]=BB65_INIT_VCED[i];
    /* Algorithm 32 is parallel; algorithm 31 has op0 -> op1 FM plus four
     * additional carrier outputs. Avoid relying on a fading modulator for
     * fundamental sustain: op5 remains strong in every patch. */
    patch[134]=(bb65_preset==2u || bb65_preset==4u || bb65_preset==5u)?30u:31u;
    patch[135]=0u;
    for(op=0u;op<6u;op++){
        q=op*21u;
        patch[q+0u]=96u;patch[q+1u]=52u;
        patch[q+2u]=35u;patch[q+3u]=65u;
        patch[q+4u]=99u;patch[q+5u]=96u;
        patch[q+6u]=94u;patch[q+7u]=0u;
        patch[q+16u]=0u;
        patch[q+17u]=0u;patch[q+18u]=1u;
        patch[q+19u]=0u;patch[q+20u]=7u;
    }
    /* Stable fundamental in all six patches. This is intentionally much
     * stronger than the 6.4 transient-focused patch's 85-level carrier. */
    patch[5u*21u+16u]=99u;
    switch(bb65_preset){
    case 0u: /* ROUND: mostly fundamental, just a touch of second harmonic */
        patch[4u*21u+16u]=39u;patch[4u*21u+18u]=2u;break;
    case 1u: /* BOOM BAP: fundamental holds; higher harmonic decays */
        patch[4u*21u+16u]=62u;patch[4u*21u+18u]=2u;
        patch[4u*21u+5u]=49u;patch[4u*21u+6u]=23u;
        patch[3u*21u+16u]=31u;patch[3u*21u+18u]=3u;break;
    case 2u: /* RUBBER: FM on op1 with slowly moving modulator */
        patch[1u*21u+16u]=84u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=56u;patch[0u*21u+18u]=2u;
        patch[0u*21u+5u]=61u;patch[0u*21u+6u]=35u;
        patch[4u*21u+16u]=28u;patch[4u*21u+18u]=2u;break;
    case 3u: /* REESE: nearby ratios / slight detune for motion */
        patch[4u*21u+16u]=86u;patch[4u*21u+18u]=1u;
        patch[4u*21u+19u]=2u;
        patch[3u*21u+16u]=42u;patch[3u*21u+18u]=2u;break;
    case 4u: /* ACID BITE: audible sustain with brighter modulated edge */
        patch[1u*21u+16u]=88u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=76u;patch[0u*21u+18u]=3u;
        patch[0u*21u+5u]=67u;patch[0u*21u+6u]=43u;
        patch[4u*21u+16u]=42u;patch[4u*21u+18u]=2u;break;
    case 5u: /* DX SLAP: strong held body behind short bright attack */
        patch[1u*21u+16u]=84u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=78u;patch[0u*21u+18u]=4u;
        patch[0u*21u+1u]=78u;patch[0u*21u+5u]=42u;
        patch[0u*21u+6u]=0u;
        patch[4u*21u+16u]=37u;patch[4u*21u+18u]=3u;break;
    default:break;
    }
}
'''

BASSLINE_NOTE=r'''static void bb65_note_on(uint32_t physical)
{
    uint8_t patch[155];
    if(physical>=27u)return;
    bb65_patch(patch);
    bb65_diag_peak=0u;bb65_diag_live_window=0u;
    bb65_diag_key=(uint8_t)physical;
    bb65_diag_triggers=(uint16_t)((bb65_diag_triggers+1u)%1000u);
    /* BASSLINE keyboard C2..D4 (MIDI 36..62), not 808 sub-note range.
     * Independent 6-op FM voice; keep all six upper FM slots untouched. */
    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(36u+physical),100u);
    bb65_active_note=(uint8_t)physical;
}
'''

BASSLINE_DIAG=r'''static void bb65_diag_refresh(uint32_t now)
{
    uint16_t recent;
    uint8_t held;
    if(bb430_page!=BB65_PAGE_BASS)return;
    if((int32_t)(now-bb65_diag_refresh_after)<0)return;
    bb65_diag_refresh_after=now+350000u*FM1_TICKS_PER_US;
    /* Unlike PK, SUS is the last 350ms of audio, and falls when a note
     * loses its sustain. Work happens in existing cooperative foreground. */
    recent=bb65_diag_live_window;
    bb65_diag_live_window=0u;
    held=bb65_held?1u:0u;
    bb65_diag_live=recent;
    if(bb65_diag_shown_peak!=bb65_diag_peak ||
       bb65_diag_shown_live!=recent || bb65_diag_shown_held!=held){
        bb65_diag_shown_peak=bb65_diag_peak;
        bb65_diag_shown_live=recent;
        bb65_diag_shown_held=held;
        bb430_mark_page();
    }
}
'''

def func(src,sig):return b643.func(src,sig)
def once(src,old,new,label):return b643.once(src,old,new,'Beta65 '+label)

def patch_source(src):
    b643.validate_source(src)
    if PRODUCT in src or 'BASS MUSICAL SUSTAIN 975' in src:
        raise SystemExit('STOP: Beta65 overlay applied twice')
    protected=(b643.b.b63.b58.ALLOC_SIG,b643.b.b63.b58.PRIOR_SIG,
        b643.b.b63.AUDIO_SERVICE,
        'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
        'static void bb64_input_scan(void)',
        'static void bb64_battery_poll(uint32_t now)',
        b643.b.SAMPLE_MIX,
        'static void bb430_enter_home_selection(uint32_t notes)',
        'static void bb430_home_controls(void)',
        'static void bb430_route_keys(uint32_t notes)',
        'static __attribute__((noinline,used)) void bb430_seq_stop(void)',
        'static void bb65_input(uint32_t notes)',
        'static void bb65_tick(uint32_t tick)',
        'static void bb65_local_arp(uint32_t now)',
        'static void bb53_mixer_controls(void)',
        'static void bb53_mixer_keys(uint32_t notes)')
    originals={s:func(src,s) for s in protected}
    # Bound the DSP modification to the existing one-voice bass branch: all
    # factory FM 6-slot DSP, sampler and drum paths are byte-for-byte unchanged.
    src=once(src,func(src,BASS_PATCH),BASSLINE_PATCH.strip(),
             'six musical sustained 155-byte VCED presets')
    src=once(src,func(src,BASS_NOTE),BASSLINE_NOTE.strip(),
             'C2-D4 note range, no test-only C4 patch')
    src=once(src,func(src,BASS_DIAG),BASSLINE_DIAG.strip(),
             '350ms sustained signal meter alongside existing PK peak')
    src=once(src,'static volatile uint16_t bb65_diag_peak;',
        'static volatile uint16_t bb65_diag_peak;\n'
        'static uint16_t bb65_diag_live_window,bb65_diag_live,bb65_diag_shown_live;\n'
        'static uint8_t bb65_diag_shown_held;\n'
        'static const char BB65_SUSTAIN_MARKER[] __attribute__((used))="BASS MUSICAL SUSTAIN 975";',
        'sustained signal and marker state')
    src=once(src,' "808 SUB","BOOM BAP","RUBBER","REESE","ACID BITE","TEST C4"',
        ' "ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"',
        'six musical preset names')
    src=once(src,'static uint8_t bb65_boost=2u;','static uint8_t bb65_boost=1u;',
             'safe default bass output X2 rather than X4')
    init=func(src,BASS_INIT)
    newinit=init.replace('bb65_diag_peak=0u;bb65_diag_shown_peak=0u;',
                         'bb65_diag_peak=0u;bb65_diag_shown_peak=0u;\n'
                         '    bb65_diag_live_window=0u;bb65_diag_live=0u;\n'
                         '    bb65_diag_shown_live=0u;bb65_diag_shown_held=0u;')
    if init==newinit:raise SystemExit('STOP: expected bass diagnostic init missing')
    src=once(src,init,newinit,'initialise sustained signal meter')
    ui=func(src,BASS_RENDER)
    newui=ui.replace('char bpm[4],lev[4],gate[4],key[4],events[4],peak[4];',
      'char bpm[4],lev[4],gate[4],key[4],events[4],peak[4],sus[4];')
    newui=newui.replace('bb40_num3(peak,(uint32_t)bb65_diag_peak);',
      'bb40_num3(peak,(uint32_t)bb65_diag_peak);\n'
      '    bb40_num3(sus,(uint32_t)bb65_diag_live);')
    newui=newui.replace('    bb903_text(px,sy,8,221,"K",BB_DIM,1);',
      '''    bb903_text(px,sy,8,207,"HELD",BB_DIM,1);
    bb903_text(px,sy,40,207,bb65_held?"YES":"NO",bb65_held?BB_GREEN:BB_RED,1);
    bb903_text(px,sy,106,207,"SUS",BB_DIM,1);
    bb903_text(px,sy,139,207,sus,bb65_diag_live?BB_GREEN:BB_RED,1);
    bb903_text(px,sy,8,221,"K",BB_DIM,1);''')
    if newui==ui or '"SUS"' not in newui:raise SystemExit('STOP: bass monitor screen change failed')
    src=once(src,ui,newui,'held-note and sustained-peak display')
    # One additional cheap max() of already-computed pre-gain bass sample.
    # No interruption, no ISR changes, no new FM voice or heap allocation.
    mix=func(src,FM_RENDER)
    prior='if(amp>(uint32_t)bb65_diag_peak)bb65_diag_peak=(uint16_t)amp;'
    updated=prior+'\n              if(amp>(uint32_t)bb65_diag_live_window)bb65_diag_live_window=(uint16_t)amp;'
    if mix.count(prior)!=1:raise SystemExit('STOP: unexpected Bass pre-gain PK audio hook')
    src=once(src,mix,mix.replace(prior,updated,1),'pre-gain 350ms sustain probe')
    # promote all inherited feature-marker identity strings to FM-1_975.
    for old,new in b643.PROMOTE:
        promoted=new.replace('974"','975"')
        src=once(src,new,promoted,'inherited feature promotion')
    for label in ('LED STABILITY BATTERY HOME', 'DR PAD LEVEL BAT RIGHT',
                  'BASS SEVENTH VOICE','BASS K4 GAIN SAFE'):
        src=once(src,'"'+label+' 974"','"'+label+' 975"',
                 'late feature marker promotion '+label)
    n=src.count('FM-1_974')
    if not n:raise SystemExit('STOP: expected Beta643 device identity absent')
    src=src.replace('FM-1_974',PRODUCT)
    if src.count(PRODUCT)!=n:raise SystemExit('STOP: identity count mismatch')
    for s,old in originals.items():
        if func(src,s)!=old:raise SystemExit('STOP: protected 6.4.3 source function changed: '+s)
    validate_source(src, expected_identity_count=n)
    return src

def validate_source(src, expected_identity_count=None):
    for key in ('"BASS MUSICAL SUSTAIN 975"',
      '"ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"',
      '(uint8_t)(36u+physical)','bb65_diag_live_window',
      'bb65_diag_live=recent;','"SUS"','"HELD"',
      'bb65_boost=1u','"BASS SEVENTH VOICE 975"',
      '"BASS K4 GAIN SAFE 975"','"DR PAD LEVEL BAT RIGHT 975"'):
        if key not in src:raise SystemExit('STOP: missing Beta65 sustained bass feature: '+key)
    for old,new in b643.PROMOTE:
        if new in src or src.count(new.replace('974"','975"'))!=1:
            raise SystemExit('STOP: stale Beta643 marker '+new)
    # The generated C file may contain the product identity in more places
    # than the *linked application* (e.g. retained banners and diagnostics).
    # Require a complete one-for-one transformation of inherited source IDs;
    # do NOT confuse source-text occurrence count with the strict TWO identity
    # records checked against the final compiled application in main().
    n=src.count(PRODUCT)
    if 'FM-1_974' in src or n<1:
        raise SystemExit('STOP: stale or missing Beta65 C-source identity '
                         f'(new count={n}, old count={src.count("FM-1_974")})')
    if expected_identity_count is not None and n!=expected_identity_count:
        raise SystemExit('STOP: Beta65 source identity promotion changed count '
                         f'(expected {expected_identity_count}, found {n})')
    if '"TEST C4"' in src or '"808 SUB"' in src:
        raise SystemExit('STOP: diagnostic-only / sub preset survived')
    if src.count('bb_msfa_voice_compute(&bb65_voice,bb65_block)')!=1:
        raise SystemExit('STOP: seventh-voice DSP no longer unique')
    # inherited cooperative audio-DMA/display refresh safeguards
    b643.b.b63.b591.require_current_lcd_guard(src)

_previous=base.SEED['materialise_beta43']
def materialise_beta65():
    hashes=_previous()
    generated=base.GEN/'bboy_beta43.c'
    src=patch_source(generated.read_text())
    generated.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(generated.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta65

_orig=base.SEED['build_app']
co=_orig.__code__;cc=list(co.co_consts);hits=[]
for i,v in enumerate(cc):
    if type(v) is bytes and v==b'FM-1_974':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_974')
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta643 link validation identity missing/ambiguous')
i,j=hits[0]
if j is None:cc[i]=b'FM-1_975'
else:
    v=list(cc[i]);v[j]=b'FM-1_975';cc[i]=tuple(v)
nc=co.replace(co_consts=tuple(cc))
if nc.co_code!=co.co_code or nc.co_names!=co.co_names:
    raise SystemExit('STOP: unrelated inherited linker validation changed')
fn=FunctionType(nc,_orig.__globals__,_orig.__name__,_orig.__defaults__,_orig.__closure__)
fn.__kwdefaults__=_orig.__kwdefaults__
base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 stock image mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: required JieLi toolchain absent')
    app,meta=base.SEED['build_app']()
    app=b643.b.b63.b63.fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for x in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if x not in core:raise SystemExit('STOP: original FM arithmetic safety guard missing')
    if b643.b.b63.b59.b56.b54._verified54 is None or app.count(b643.b.b63.b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: original FM factory sounds changed')
    if len(b643.b.b63.b59.b56.b53._encoded53)!=16:
        raise SystemExit('STOP: drum bank count wrong')
    for x in b643.b.b63.b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum bank altered '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: sampler payload altered '+x['letter'])
    for v in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: DX7 factory bank altered')
    labels=tuple(z.encode() for z in ('BBOY STARTUP 975','SEQ DESKTOP PARITY 975',
       'FM PERFORMANCE CHORD ARP 975','FM VOICE PRIORITY CLEAR 975',
       'FM SIX VOICE SAFE DSP 975','FM USER CHORD SIX 975',
       'DRUM LANE REC SAFE 975','FM SIX VOICE CPU TEST 975',
       'FM SIX VOICE PEAK 975','FM DIAG LCD IDLE 975',
       'FM SIX NOTE CHORD SEQ 975','FM OCTAVE LIVE MIDI 975',
       'EXT FM PITCH LIVE DR RESIZE 975','DR GLO CLEAR UI CLEAN 975',
       'LED STABILITY BATTERY HOME 975','DR PAD LEVEL BAT RIGHT 975',
       'BASS SEVENTH VOICE 975','BASS K4 GAIN SAFE 975','BASS MUSICAL SUSTAIN 975'))
    for x in labels:
        if app.count(x)!=1:raise SystemExit('STOP: linked feature missing '+repr(x))
    for x in (b'BETA 4.3.2 FM-1_975',b'IDENTITY FM-1_975'):
        if app.count(x)!=1:raise SystemExit('STOP: missing device identity '+repr(x))
    if app.count(b'FM-1_975')!=2 or b'FM-1_974' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale or unexpected embedded firmware identity')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<MIN_FREE_APP:raise SystemExit('STOP: app space reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: static RAM or fast RAM limit exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta65.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
          cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta65_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: package preflight failure')
    report=['B-BOY BETA 6.5 -- PLAYABLE BASSLINE SUSTAIN / MUSICAL PRESETS',
       '='*64,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
       f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
       f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
       f'Free app tail: {reserve}',
       f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
       f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
       f'Entry point: 0x{meta["entry"]:08X}',
       f'Stock SHA256: {info["stock_sha256"]}',
       f'SLOOP HAL: {meta["sloop_commit"]}',
       'SOUND: musical C2-D4 keyboard, sustained fundamental operator on all six presets',
       'PRESETS: ROUND BOOM BAP RUBBER REESE ACID BITE DX SLAP',
       'DIAGNOSTIC: K / ON / PK plus HELD / SUS (recent 350ms peak, raw pre-gain)',
       'BASS: K4 X1/X2/X4/X8 now defaults to X2; boost and six-bus mixer retained',
       'RETAINED: 6 FM voices, drum levels, five-tile Home, bass 64-step sequencer',
       'LED: flicker unchanged, deferred by user',
       'LIMIT: sonic character/sustain/CPU not yet verified on FM-1 hardware',
       'CANDIDATE ONLY: independent binary audit required before flashing']
    (base.BUILD/'Beta65_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + build report + preflight for independent audit BEFORE flashing')
if __name__=='__main__':main()
