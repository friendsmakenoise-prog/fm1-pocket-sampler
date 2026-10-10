#!/usr/bin/env python3
"""B-Boy Beta 5.3.1: strict mono FM sequencer recording and playback.

Surgical overlay atop the user-tested 5.3 16-hit kit/mixer; never touches
sample conversion, drum voices, the 16 drum event lanes, LCD DMA, or flash
partition geometry. The entire 5.3 source/payload validation runs first.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B53=HERE/'build_beta53.py'
if not B53.is_file():raise SystemExit('STOP: validated Beta 5.3 builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta53_proven_mono',B53)
b53=importlib.util.module_from_spec(spec);spec.loader.exec_module(b53)
base=b53.base
PRODUCT='FM-1_957'
MIN_FREE_APP=16384
if len(PRODUCT)!=8:raise SystemExit('STOP: invalid eight-char firmware ID')

# These are literal replacements against the completed Beta 5.3 source.
# The inherited Beta 4.8 logic would otherwise insert a second note even
# while the Beta 4.9 performance engine is in MONO mode.
STORAGE_OLD='''        if(track==BB430_TRACK_FM){
            uint8_t first=bb430_seq_event[track][step];
            if(first==BB430_EVENT_EMPTY){bb430_seq_event[track][step]=(uint8_t)event;bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]==BB48_NONE){bb48_note2[step]=(uint8_t)event;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]!=(uint8_t)event)return;
        }else bb430_seq_event[track][step]=(uint8_t)event;'''
STORAGE_NEW='''        if(track==BB430_TRACK_FM){
            uint8_t first=bb430_seq_event[track][step];
            if(event>=27u)return;
            if(bb49_mode==1u){
                /* MONO: last note entered at a step replaces the whole chord.
                 * POLY data at untouched steps stays intact for mode switching. */
                if(first!=(uint8_t)event)bb440_fm_gate[step]=75u;
                bb430_seq_event[track][step]=(uint8_t)event;
                bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;
            } else if(first==BB430_EVENT_EMPTY){
                bb430_seq_event[track][step]=(uint8_t)event;bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;
            } else if(first!=(uint8_t)event && bb48_note2[step]==BB48_NONE){
                bb48_note2[step]=(uint8_t)event;bb48_gate2[step]=75u;
            } else if(first!=(uint8_t)event && bb48_note2[step]!=(uint8_t)event)return;
        }else bb430_seq_event[track][step]=(uint8_t)event;'''

# On MONO playback, a new sequenced note replaces all previous *sequenced*
# gates even if the old note has a very long recorded duration. Note-off uses
# the already proven voice release path rather than hard-resetting an envelope.
MONO_PLAY='''    if(bb49_mode==1u){
        uint32_t mk=(uint32_t)bb430_seq_event[BB430_TRACK_FM][step],mg,md;
        if(mk>=27u)return;
        mg=(uint32_t)bb440_fm_gate[step];if(mg<10u)mg=10u;
        md=(bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM])*mg+99u)/100u;
        if(!md)md=1u;
        if(bb48_seq_mask){
            bb48_seq_mask=0u;
            bb48_drive(bb48_held_physical); /* old note-off before next note-on */
        }
        bb48_seq_off_tick[mk]=abs_tick+md;
        bb48_seq_mask=1u<<mk;
        bb48_drive(bb48_held_physical);
        return;
    }
'''

DRIVE_OLD='    bb47_poly_keys(bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask));'
DRIVE_NEW='''    uint32_t live=bb49_perf_map(bb48_held_physical);
    if(bb49_mode==1u && bb48_seq_mask){
        /* Switching modes while an old two-note gate is held must not
         * continue sounding a second sequenced note or a live+SEQ stack. */
        bb48_seq_mask&=(0u-bb48_seq_mask);
        live=0u; /* sequencer has priority over live audition in MONO */
    }
    bb47_poly_keys(bb50_priority_mask(live,bb48_seq_mask));'''

MODE_OLD='bb49_mode=(uint8_t)(n%4);bb49_perf_reset();'
MODE_NEW='bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb48_drive(bb48_held_physical);'

# Prevent an in-progress recording of the replaced note from occupying one
# of the two note-duration capture slots after MONO replaces that same step.
RECORD_OLD='''    if(step>=BB430_SEQ_STEPS)return;
    if(bb430_seq_event[BB430_TRACK_FM][step]==note)slot=0u;'''
RECORD_NEW='''    if(step>=BB430_SEQ_STEPS)return;
    if(bb49_mode==1u){
        for(i=0u;i<2u;i++)if(bb48_record_active[i] &&
            bb48_record_step[i]==step && bb48_record_note[i]!=note)
            bb48_record_active[i]=0u;
    }
    if(bb430_seq_event[BB430_TRACK_FM][step]==note)slot=0u;'''


def change_function(src,signature,old,new,why):
    return b53.edit_function(src,signature,old,new,'5.3.1 '+why)


def patch_source(src: str) -> str:
    if src.count('"BBOY STARTUP 956"')!=1 or src.count('"BB01 SIXTEEN DRUMS 956"')!=1:
        raise SystemExit('STOP: Beta 5.3 source identity missing; refusing monophonic patch')
    if '"FM MONO SEQ RULES 957"' in src:raise SystemExit('STOP: monophonic patch already present')
    for old,new in (
        ('"BBOY STARTUP 956"','"BBOY STARTUP 957"'),
        ('"SEQ DESKTOP PARITY 956"','"SEQ DESKTOP PARITY 957"'),
        ('"FM PERFORMANCE CHORD ARP 956"','"FM PERFORMANCE CHORD ARP 957"'),
        ('"FM VOICE PRIORITY CLEAR 956"','"FM VOICE PRIORITY CLEAR 957"'),
    ):
        src=b53.once(src,old,new,'5.3.1 identity')
    old_id=src.count('FM-1_956')
    if old_id<1 or 'FM-1_957' in src:raise SystemExit('STOP: malformed ID before 5.3.1')
    src=src.replace('FM-1_956','FM-1_957')
    if src.count('FM-1_957')!=old_id:raise SystemExit('STOP: incomplete identity promotion')
    src=b53.once(src,
        'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
        'static const char BB531_MONO_MARKER[] __attribute__((used))="FM MONO SEQ RULES 957";\n'
        'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
        'insert linked new feature marker')
    src=change_function(src,
        'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
        STORAGE_OLD,STORAGE_NEW,'MONO last-write-wins / POLY keeps second note')
    src=change_function(src,'static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick)',
        '    if (step>=BB430_SEQ_STEPS) return;\n    keys[0]',
        '    if (step>=BB430_SEQ_STEPS) return;\n'+MONO_PLAY+'    keys[0]',
        'MONO suppress second note and release previous overlapping gate')
    src=change_function(src,'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
        DRIVE_OLD,DRIVE_NEW,'MONO real-time voice priority while live keys are held')
    src=change_function(src,'static void bb49_perf_controls(void)',
        MODE_OLD,MODE_NEW,'mode change immediately applies mono gating')
    src=change_function(src,'static __attribute__((noinline,used)) void bb48_record_press(uint32_t note)',
        RECORD_OLD,RECORD_NEW,'cancel replaced pitch gate-capture safely')
    # Mono feedback in the existing FM sequencer header (y=30, above grid).
    src=change_function(src,'static void bb430_render_seq(uint16_t *px,uint32_t sy)',
        '    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {',
        '    if(t==BB430_TRACK_FM) bb903_text(px,sy,8,30,bb49_mode==1u?"MONO 1 NOTE":"POLY 2 NOTES",\n'
        '        bb49_mode==1u?BB40_ORANGE:BB_CYAN,1);\n'
        '    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {',
        'sequencer header reflects active mono/poly storage')
    validate_source(src)
    return src


def validate_source(src: str):
    for req in ('"BBOY STARTUP 957"','"SEQ DESKTOP PARITY 957"',
                '"FM PERFORMANCE CHORD ARP 957"','"FM VOICE PRIORITY CLEAR 957"',
                '"FM MONO SEQ RULES 957"','"BB01 SIXTEEN DRUMS 956"',
                '"MIXER REAL FIVE BUS 956"','#define BB52_PADS 16u',
                'if(bb49_mode==1u){','bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;',
                'bb48_drive(bb48_held_physical);','"MONO 1 NOTE"','"POLY 2 NOTES"'):
        if req not in src:raise SystemExit('STOP: missing mono safety gate '+req)
    if 'FM-1_956' in src or src.count('FM-1_957')<1:
        raise SystemExit('STOP: stale/missing 5.3.1 uploader ID')
    for req in ('static void bb440_store_event(uint32_t track',
                'static __attribute__((noinline,used)) void bb48_step_play(uint32_t step',
                'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'):
        if src.count(req)!=1:raise SystemExit('STOP: sequencer function duplicated '+req)
    # Fail closed if old unguarded two-note writer or drive path survived.
    if STORAGE_OLD in src or DRIVE_OLD in src:raise SystemExit('STOP: old unconditional poly path survived')
    if src.count('static const char BB531_MONO_MARKER[]')!=1:
        raise SystemExit('STOP: missing/nonunique new feature marker')


_old_materialise=base.SEED['materialise_beta43']
def materialise_beta531():
    h=_old_materialise()  # all Beta 5.3 / 5.2.1 / 5.1 provenance and source gates first
    path=base.GEN/'bboy_beta43.c'
    out=patch_source(path.read_text());path.write_text(out)
    h['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return h
base.SEED['materialise_beta43']=materialise_beta531

# Preserve the inherited linker's complete program/validator, changing only
# its 8-byte expected product ID. No validation checks removed or bypassed.
_original=base.SEED['build_app']
code=_original.__code__;cs=list(code.co_consts);found=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==b'FM-1_956':found.append((i,None))
    elif type(c) is tuple:found.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==b'FM-1_956')
if len(found)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: inherited 5.3 compiled marker gate ambiguous')
i,j=found[0]
if j is None:cs[i]=b'FM-1_957'
else:
    t=list(cs[i]);t[j]=b'FM-1_957';cs[i]=tuple(t)
modified=code.replace(co_consts=tuple(cs))
if modified.co_code!=code.co_code or modified.co_names!=code.co_names or modified.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: inherited linker validation program changed')
_revised=FunctionType(modified,_original.__globals__,_original.__name__,_original.__defaults__,_original.__closure__)
_revised.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=_revised


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 stock reference hash mismatch')
    b53.b521.b51.b47.b46.factory.validated_voices()
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Docker Desktop unavailable')
    app,meta=base.SEED['build_app']();source=(base.GEN/'bboy_beta43.c').read_text()
    if len(b53._encoded53)!=16:raise SystemExit('STOP: inherited 16-sample kit not encoded')
    validate_source(source)
    for hit in b53._encoded53:
        if app.count(hit['coded'])!=1:raise SystemExit('STOP: compiled BB01 sample absent/duplicated '+hit['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: A/B/C source changed '+sample['letter'])
    for voice in b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory DX7 voice changed')
    for tag in (b'BBOY STARTUP 957',b'SEQ DESKTOP PARITY 957',
                b'FM PERFORMANCE CHORD ARP 957',b'FM VOICE PRIORITY CLEAR 957',
                b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',
                b'MIXER REAL FIVE BUS 956',b'MODE STATE LED AUDIT 956',
                b'DRUM INDEPENDENT LANES 954',b'DRUM UI STABLE SELECT 955'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked feature marker missing/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_957',b'IDENTITY FM-1_957'):
        if app.count(tag)!=1:raise SystemExit('STOP: firmware identity missing/duplicated '+repr(tag))
    if app.count(b'FM-1_957')!=2 or b'FM-1_956' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale/unsafe candidate identity')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: insufficient spare application flash')
    if meta['ram_data_bss']>98304 or meta['ram_text']>24576:
        raise SystemExit('STOP: RAM/tightly coupled code limit exceeded')
    pkg,pkgmeta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta531.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta531_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:out.unlink(missing_ok=True);raise SystemExit('STOP: stock protected-layout preflight failed')
    report=['B-BOY BETA 5.3.1 - FM SEQUENCER MONO/POLY NOTE RULES','='*60,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',f'Package SHA256: {pkgmeta["package_sha256"]}',
        f'Package bytes: {len(pkg)}',f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / 98304',
        f'RAM flash code: {meta["ram_text"]} / 24576',f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {pkgmeta["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        'MONO step entry / REC / OVR / WAIT: one note per FM step; last-write-wins',
        'MONO playback: previous sequencer gate released before next pitch; only one sequence voice requested',
        'MONO mode change: prior poly notes remain stored until edited; audible note stack collapses',
        'POLY/CHORD: inherited two-note step and independent note gate behaviour unchanged',
        'FM sequencer displays MONO 1 NOTE or POLY 2 NOTES state',
        'UNCHANGED: BB01 sixteen-sample kit and lanes, A/B/C, mixer, LEDs, LCD, FM factory voices',
        f'BB01 audio: {len(b53._encoded53)} source-hash verified, {sum(len(x["coded"]) for x in b53._encoded53)} compressed bytes',
        'LIMIT: no persistence across power-off. New FM behaviour needs listening test.',
        'DO NOT FLASH until firmware, report and preflight independently audited.']
    (base.BUILD/'Beta531_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('Upload FM1_BBoy_Hardware_Beta531.fwsc, Beta531_Build_Report.txt and Beta531_Preflight.txt for independent audit.')

if __name__=='__main__':main()
