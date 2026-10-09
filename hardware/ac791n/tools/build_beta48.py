#!/usr/bin/env python3
"""B-Boy hardware Beta 4.8: two-note FM sequence pilot over proven 4.7.1.

Limited to two simultaneously sounding FM voices. Keeps existing REC/OVR/WAIT,
FREE/CURR/QNTZ, 96 PPQN, per-step gate, mute, undo and HALF/DOUBLE controls.
Does not claim desktop's six-note chords, arp engine or 12-voice synthesizer.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,re,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
OLD=HERE/'build_beta471.py'
if not OLD.is_file(): raise SystemExit('STOP: Beta 4.7.1 FIX2 builder required')
spec=importlib.util.spec_from_file_location('bboy_beta471_proven',OLD)
b471=importlib.util.module_from_spec(spec);spec.loader.exec_module(b471)
b47=b471.b47
base=b471.base
PRODUCT='FM-1_949'
if len(PRODUCT.encode('ascii'))!=8:raise SystemExit('STOP: invalid outer product ID')
MIN_FREE_APP=8192


def once(s,old,new,where):
    if s.count(old)!=1:raise SystemExit(f'STOP: Beta48 {where} anchor count {s.count(old)} != 1')
    return s.replace(old,new,1)


def func(s,name,old,new,where):
    if s.count(name)!=1:raise SystemExit(f'STOP: Beta48 {where} signature not unique')
    a=s.index(name);o=s.index('{',a+len(name));b=base._find_matching_brace(s,o)+1
    return s[:a]+once(s[a:b],old,new,where)+s[b:]


def func_n(s,name,old,new,where,expected):
    """Replace a verified number of equal branches within one C function.

    FM SEQ has identical sampler and drum audio-off tails; unlike func(),
    both must be patched together. Preserve fail-closed source matching.
    """
    if s.count(name)!=1:raise SystemExit(f'STOP: Beta48 {where} signature not unique')
    a=s.index(name);o=s.index('{',a+len(name));b=base._find_matching_brace(s,o)+1
    body=s[a:b];count=body.count(old)
    if count!=expected:
        raise SystemExit(f'STOP: Beta48 {where} anchor count {count} != {expected}')
    return s[:a]+body.replace(old,new,expected)+s[b:]


def append_before_end(s,name,body):
    if s.count(name)!=1:raise SystemExit('STOP: function missing '+name)
    a=s.index(name);o=s.index('{',a+len(name));b=base._find_matching_brace(s,o)
    return s[:b]+body+'\n'+s[b:]


def patch_beta48(src):
    for marker in ('"BBOY STARTUP 9471"','"SEQ DESKTOP PARITY 9471"',
                   '"FM RETRIGGER 9471"','"FM TWO VOICE KEYBED 947"'):
        if src.count(marker)!=1:raise SystemExit('STOP: source identity mismatch '+marker)
    src=once(src,'"BBOY STARTUP 9471"','"BBOY STARTUP 949"','startup ID')
    src=once(src,'"SEQ DESKTOP PARITY 9471"','"SEQ DESKTOP PARITY 949"','sequence ID')
    src=src.replace('FM-1_9471','FM-1_949')
    globals_='''
#define BB48_NONE 0xFFu
static uint8_t bb48_note2[BB430_SEQ_STEPS],bb48_undo_note2[BB430_SEQ_STEPS];
static uint16_t bb48_gate2[BB430_SEQ_STEPS],bb48_undo_gate2[BB430_SEQ_STEPS];
static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;
static uint8_t bb48_record_active[2],bb48_record_note[2],bb48_record_step[2],bb48_record_slot[2];
static uint32_t bb48_record_begin[2];
'''
    src=once(src,'static bb_msfa_voice_t bb47_extra_voice;',
             'static bb_msfa_voice_t bb47_extra_voice;\nstatic void bb48_drive(uint32_t notes);',
             'early drum-page poly drive prototype')
    # The first global declarations appear with all other sequencer fields;
    # the helper's own definitions only need forward function declarations.
    src=once(src,'static uint16_t bb440_fm_gate[BB430_SEQ_STEPS];',
             'static uint16_t bb440_fm_gate[BB430_SEQ_STEPS];\n'+globals_, 'FM poly lane storage')
    helpers=(HERE/'beta48/poly_seq.inc').read_text()
    # Definitions were inserted above; helpers own functions and the linked marker.
    begin=helpers.index('static const char BB48_SEQ_MARKER')
    defs=helpers.index('static uint8_t bb48_note2')
    fn=helpers.index('static __attribute__((noinline,used)) void bb48_drive')
    helpers=helpers[begin:defs].replace('#define BB48_NONE 0xFFu','')+helpers[fn:]
    src=once(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             helpers+'\nstatic void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             'FM poly sequencer helpers')
    # FM event scheduling: no direct mono noteOn that would trample slot A.
    old='''            bb430_seq_noteoff_fm();
            bb_fm_note_on((uint32_t)ev); bb430_fm_gate_key=ev;
            gate=(uint32_t)bb440_fm_gate[step]; if (gate<10u) gate=10u;
            dur=(bb440_grid_ticks(bb440_seq_grid[track])*gate+99u)/100u; if (!dur) dur=1u;
            bb440_fm_noteoff_tick=abs_tick+dur; bb440_fm_noteoff_active=1u;'''
    src=func(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             old,'            bb48_step_play(step,abs_tick);','two-note tick dispatch')
    src=func(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             'uint8_t ev; uint32_t p,gate,dur;', 'uint8_t ev; uint32_t p;', 'remove obsolete mono locals')
    src=func(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
             '    if (bb440_fm_noteoff_active',
             '    bb48_tick_noteoffs(tick);\n    if (bb440_fm_noteoff_active',
             'independent note-off clock')
    # Transport gate state and recording pending states are cleared together.
    src=func(src,'static __attribute__((noinline,used)) void bb430_seq_stop(void)',
             '    bb445_fm_pending=0u;',
             '    bb445_fm_pending=0u; bb48_record_cancel(); bb48_seq_reset();',
             'stop cleanly')
    src=func(src,'static void bb440_clear_track(uint32_t track)',
             '        if (track==BB430_TRACK_FM) bb440_fm_gate[s]=75u;',
             '        if (track==BB430_TRACK_FM) { bb440_fm_gate[s]=75u; bb48_note2[s]=BB48_NONE; bb48_gate2[s]=75u; }',
             'replace/clear both notes')
    src=func(src,'static void bb440_capture_undo(uint32_t track)',
             '        bb440_undo_fm_gate[s]=track==BB430_TRACK_FM?bb440_fm_gate[s]:75u;',
             '        bb440_undo_fm_gate[s]=track==BB430_TRACK_FM?bb440_fm_gate[s]:75u;\n'
             '        if(track==BB430_TRACK_FM){bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];}',
             'two-note undo snapshot')
    src=func(src,'static __attribute__((noinline,used)) void bb440_undo(void)',
             '        if (t==BB430_TRACK_FM) bb440_fm_gate[s]=bb440_undo_fm_gate[s];',
             '        if (t==BB430_TRACK_FM) { bb440_fm_gate[s]=bb440_undo_fm_gate[s];bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s]; }',
             'two-note undo restore')
    # If a slot already contains a different first note, add a second instead
    # of overwriting the first in OVERDUB or near-simultaneous recording.
    src=func(src,'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
       '        bb430_seq_event[track][step]=(uint8_t)event;',
       '''        if(track==BB430_TRACK_FM){
            uint8_t first=bb430_seq_event[track][step];
            if(first==BB430_EVENT_EMPTY){bb430_seq_event[track][step]=(uint8_t)event;bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]==BB48_NONE){bb48_note2[step]=(uint8_t)event;bb48_gate2[step]=75u;}
            else if(first!=(uint8_t)event && bb48_note2[step]!=(uint8_t)event)return;
        }else bb430_seq_event[track][step]=(uint8_t)event;''',
       'two-note REC/OVR and step entry')
    # Clear and pattern-length tools retain poly sidecars.
    src=func(src,'static __attribute__((noinline,used)) void bb431_seq_clear_current(void)',
             '    else bb430_seq_event[track][step]=BB430_EVENT_EMPTY;',
             '    else bb430_seq_event[track][step]=BB430_EVENT_EMPTY;\n'
             '    if(track==BB430_TRACK_FM){bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}',
             'clear entire two-note step')
    src=func(src,'static void bb440_half_double(uint32_t tool)',
             '            bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;',
             '            bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;\n'
             '            if(t==BB430_TRACK_FM){bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;}',
             'half pattern')
    src=func(src,'static void bb440_half_double(uint32_t tool)',
             '            if (t==BB430_TRACK_FM) bb440_fm_gate[len+s]=bb440_fm_gate[s];',
             '            if (t==BB430_TRACK_FM){bb440_fm_gate[len+s]=bb440_fm_gate[s];bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];}',
             'double pattern')
    # Quantise shifts secondary notes with whichever first-note event wins a
    # collision in the existing deterministic 4.4 nearest-grid quantiser.
    src=func(src,'static __attribute__((noinline,used)) void bb440_quantize_current(void)',
       '    bb440_capture_undo(t); len=(uint32_t)bb440_seq_length[t]; period=bb440_track_period(t);',
       '''    bb440_capture_undo(t); len=(uint32_t)bb440_seq_length[t]; period=bb440_track_period(t);
    if(t==BB430_TRACK_FM){
        uint8_t qnote[BB430_SEQ_STEPS];uint16_t qgate[BB430_SEQ_STEPS],qbest[BB430_SEQ_STEPS];
        for(s=0u;s<BB430_SEQ_STEPS;s++){qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;}
        for(s=0u;s<len;s++)if(bb440_event_active(t,s)){
            uint32_t actual=bb440_seq_free[t][s]?(uint32_t)(bb440_seq_raw_tick[t][s]%period):bb440_step_tick(t,s)%period;
            uint32_t q=bb440_nearest_grid_step(t,actual);
            uint32_t dist=bb440_circ_dist(actual,bb440_step_tick(t,q)%period,period);
            if(dist<qbest[q]){qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];}
        }
        /* Original event quantiser below selects the same nearest winner. */
        for(s=0u;s<BB430_SEQ_STEPS;s++){bb48_undo_note2[s]=qnote[s];bb48_undo_gate2[s]=qgate[s];}
    }''', 'quantisation sidecar staging')
    src=func(src,'static __attribute__((noinline,used)) void bb440_quantize_current(void)',
       '        if (t==BB430_TRACK_FM) bb440_fm_gate[s]=gate[s];',
       '        if (t==BB430_TRACK_FM){bb440_fm_gate[s]=gate[s];bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];}',
       'quantisation sidecar follow')
    # Replace the quantiser's scratch stage without touching the undo snapshot.
    src=func(src,'static __attribute__((noinline,used)) void bb440_quantize_current(void)',
             'bb48_undo_note2[s]=qnote[s];bb48_undo_gate2[s]=qgate[s];',
             'bb48_q_note2[s]=qnote[s];bb48_q_gate2[s]=qgate[s];', 'quant scratch stage')
    src=func(src,'static __attribute__((noinline,used)) void bb440_quantize_current(void)',
             'bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];',
             'bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];',
             'quant scratch playback')
    src=once(src,'static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;',
             'static uint32_t bb48_seq_mask,bb48_seq_off_tick[27],bb48_held_physical;\n'
             'static uint8_t bb48_q_note2[BB430_SEQ_STEPS];static uint16_t bb48_q_gate2[BB430_SEQ_STEPS];',
             'quantisation scratch')
    # Initialise second note sentinel so note zero stays a valid pitch.
    src=func(src,'static void bb430_init(void)',
             'bb430_seq_event[BB430_TRACK_DR][s]=0u; bb440_fm_gate[s]=75u;',
             'bb430_seq_event[BB430_TRACK_DR][s]=0u; bb440_fm_gate[s]=75u;\n'
             '        bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;',
             'initialise poly lane')
    # Recorded physical key durations: two independent pending gates.
    src=func(src,'static void bb430_seq_keys(uint32_t notes)',
       '''        bb445_fm_poll_release(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) {
            bb440_handle_key_event(k); bb445_fm_press(k); break;
        }''',
       '''        bb48_record_release(notes);
        for(k=0u;k<27u;k++)if(pressed&(1u<<k)){
            bb440_handle_key_event(k);bb48_record_press(k);
        }''', 'two-key physical capture')
    src=func(src,'static void bb430_seq_keys(uint32_t notes)',
             'bb_sample_from_keys(0u); bb_fm_from_keys(notes);',
             'bb_sample_from_keys(0u); bb48_drive(notes);',
             'two-note SEQ key audition')
    # Both the sampler and drum SEQ branches carry the same FM-off tail.
    # Patch them together, but still require exactly two matches.
    src=func_n(src,'static void bb430_seq_keys(uint32_t notes)',
             'bb_sample_from_keys(0u); bb_fm_from_keys(0u);',
             'bb_sample_from_keys(0u); bb48_drive(0u);',
             'sampler and drum SEQ FM poly playback',2)
    src=func(src,'static void bb430_route_keys(uint32_t notes)',
             '            bb47_poly_all_off(notes);\n            bb_fm_from_keys(notes);',
             '            bb48_drive(notes);',
             'running SYNTH route uses same poly engine')
    # b47 still has 'if(bb_prev_notes)bb_fm_from_keys(0u)' in stopped branch;
    # preserve it, since the original mono handoff is not involved then.
    # In non-FM pages, use the sequencer note mask to preserve playback.
    src=func(src,'static void bb430_route_keys(uint32_t notes)',
             'bb_sample_from_keys(0u); bb_fm_from_keys(0u); return;',
             'bb_sample_from_keys(0u); bb48_drive(0u); return;',
             'HOME and MIXER playback')
    src=func(src,'static void bb430_route_keys(uint32_t notes)',
             'bb410_track_keys(notes); bb_sample_from_keys(0u); bb_fm_from_keys(0u);',
             'bb410_track_keys(notes); bb_sample_from_keys(0u); bb48_drive(0u);',
             'SAMPLER page playback')
    src=func(src,'static __attribute__((noinline,used)) void bb430_drum_keys(uint32_t notes)',
             'bb_sample_from_keys(0u); bb_fm_from_keys(0u);',
             'bb_sample_from_keys(0u); bb48_drive(0u);',
             'DRUM page playback')
    # Show the 2-note state in FM note-edit screen without changing controls.
    src=func(src,'static void bb430_render_seq(uint16_t *px,uint32_t sy)',
             '"FM NOTE",BB40_PINK,1', '"FM POLY2",BB40_PINK,1',
             'visual cue in FM STEP/NOTE edit')
    for marker in ('"BBOY STARTUP 949"','"SEQ DESKTOP PARITY 949"',
                   '"FM TWO NOTE SEQ 949"','"FM RETRIGGER 9471"'):
        if src.count(marker)!=1:raise SystemExit('STOP: missing/nonunique Beta 4.8 marker '+marker)
    return src

def beta44_validation_copy(src: str) -> str:
    """Adapt the obsolete Beta 4.4 mono SYNTH route check on a disposable copy only.

    The real Beta 4.8 source MUST keep its two-voice sequencer-aware route.
    All other original 4.4 checks remain fully enabled and unchanged.
    """
    signature = 'static void bb430_route_keys(uint32_t notes)'
    if src.count(signature) != 1:
        raise SystemExit('STOP: Beta48 route safety signature not unique')
    start = src.index(signature)
    op = src.index('{', start + len(signature))
    end = base._find_matching_brace(src, op) + 1
    route = src[start:end]
    required = (
        'if (bb430_seq_running)',
        'bb48_drive(notes);',
        'bb47_poly_keys(notes);',
        'bb48_drive(0u);',
        'bb430_drum_keys(notes);',
    )
    for marker in required:
        if marker not in route:
            raise SystemExit('STOP: Beta48 missing live poly route: '+marker)
    if route.count('bb48_drive(notes);') != 1:
        raise SystemExit('STOP: Beta48 SYNTH running poly route not unique')
    if 'bb_fm_from_keys(notes);' in route:
        raise SystemExit('STOP: Beta48 obsolete mono synth route survived')
    # Rewrite only the transient legacy-validator copy, NOT the real source.
    return src[:start] + route.replace('bb48_drive(notes);',
        'bb_fm_from_keys(notes);', 1) + src[end:]


def beta44_retained_validation_copy(src: str) -> str:
    """Validate evolved FM routes WITHOUT weakening the legacy safety checker.

    Beta 4.7's materialiser invokes the full Beta 4.4 retained-payload
    validator on its produced source *before* the Beta 4.8 main() checks run.
    That validator requires both an obsolete mono SYNTH route and a mono
    sequencer dispatch. Adapt ONLY a disposable copy AFTER proving the real
    polyphonic route and tick dispatch exist in their respective functions.
    All original protected-bank, sampler, drum and layout checks still run.
    """
    checked = beta44_validation_copy(src)
    sig = 'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)'
    if checked.count(sig) != 1:
        raise SystemExit('STOP: Beta48 retained validator FM dispatch signature not unique')
    st = checked.index(sig)
    op = checked.index('{', st + len(sig))
    en = base._find_matching_brace(checked, op) + 1
    disp = checked[st:en]
    actual = 'bb48_step_play(step,abs_tick);'
    if disp.count(actual) != 1 or 'bb_fm_note_on(' in disp:
        raise SystemExit('STOP: Beta48 real two-note sequencer dispatch missing/duplicated')
    # Verify the independent release scheduler is still in the same source.
    ticksig = 'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)'
    if checked.count(ticksig) != 1:
        raise SystemExit('STOP: Beta48 independent FM gate tick dispatcher missing')
    tickstart = checked.index(ticksig)
    tickop = checked.index('{', tickstart + len(ticksig))
    tickend = base._find_matching_brace(checked, tickop) + 1
    if checked[tickstart:tickend].count('bb48_tick_noteoffs(tick);') != 1:
        raise SystemExit('STOP: Beta48 independent polyphonic note-off clock missing')
    # The obsolete B4.4 check only looks for this mono call in the FM branch.
    # This replacement is NEVER written to disk or compiled.
    return checked[:st] + disp.replace(actual, 'bb_fm_note_on((uint32_t)ev);', 1) + checked[en:]


_original_beta44_retained = base.validate_beta44_retained_payloads

def beta48_guarded_retained(before: str, after: str, drums):
    """Preserve all inherited gates; normalise only Beta48's intentional delta."""
    if '"BBOY STARTUP 949"' not in after:
        return _original_beta44_retained(before, after, drums)
    if after.count('"BBOY STARTUP 949"') != 1 or '"FM TWO NOTE SEQ 949"' not in after:
        raise SystemExit('STOP: Beta48 inherited payload validator called with malformed identity')
    if '"BBOY STARTUP 946"' not in before:
        raise SystemExit('STOP: Beta48 inherited baseline changed unexpectedly')
    validation_only = beta44_retained_validation_copy(after)
    return _original_beta44_retained(before, validation_only, drums)

# Beta 4.7's inherited materialiser invokes this symbol BEFORE main() runs.
# Install the compatibility wrapper at the shared Beta 4.4 validator entry,
# rather than modifying its source or disabling a validation step.
base.validate_beta44_retained_payloads = beta48_guarded_retained


old_patch=b47.patch_poly_source
def patch_chain(s):return patch_beta48(old_patch(s))
b47.patch_poly_source=patch_chain

# Only promote the exactly-identified Beta471 linked identity check; leave all
# inherited OTA/boot/source safety checks fully enabled.
def promote_guard():
    old=b'FM-1_9471';new=b'FM-1_949'
    fn=base.SEED['build_app'];code=fn.__code__;constants=list(code.co_consts)
    loc=[]
    for i,c in enumerate(constants):
        if type(c) is bytes and c==old:loc.append((i,None))
        elif type(c) is tuple:loc.extend((i,j) for j,v in enumerate(c) if type(v) is bytes and v==old)
    if len(loc)!=1 or 'required_markers' not in code.co_varnames:raise SystemExit('STOP: inherited 9471 guard mismatch')
    i,j=loc[0]
    if j is None:constants[i]=new
    else:
        xs=list(constants[i]);xs[j]=new;constants[i]=tuple(xs)
    newcode=code.replace(co_consts=tuple(constants))
    if newcode.co_code!=code.co_code or newcode.co_varnames!=code.co_varnames or newcode.co_names!=code.co_names:
        raise SystemExit('STOP: unsafe linked guard rewrite')
    f=FunctionType(newcode,fn.__globals__,fn.__name__,fn.__defaults__,fn.__closure__)
    f.__kwdefaults__=fn.__kwdefaults__;base.SEED['build_app']=f
promote_guard()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',required=True,type=Path);args=ap.parse_args()
    raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:raise SystemExit('STOP: stock V15 SHA mismatch')
    b47.b46.factory.validated_voices()
    if base.base.use_docker():
        r=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if r.returncode:raise SystemExit('STOP: Docker required')
    app,build=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    base.DXBANK['validate_bank_source'](src)
    drums=base.DRUM['read_bank']()
    # The untouched Beta 4.3.2 final DRUM validator also carries an obsolete
    # assertion that the SYNTH route must call bb_fm_from_keys(notes). This
    # call occurs only in the post-link Beta48 main(), after the earlier 4.4
    # retained-payload validation. Run all original 4.3.2 drum, PCM, routing
    # checks on a temporary compatibility copy; the actual generated source
    # and linked firmware always retain bb48_drive(notes).
    base.B432_FINAL_DRUM(beta44_validation_copy(src),drums)
    bank=base.SOURCE_BANK()
    b47.b46.b45.validate_beta45_source_bank(src.replace('"BBOY STARTUP 949"','"BBOY STARTUP 945"'),bank)
    frozen=src.replace('"BBOY STARTUP 949"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 949"','"SEQ DESKTOP PARITY 940"').replace('FM-1_949','FM-1_940')
    # Verify Beta 4.8 poly routing first; adapt only an in-memory copy for
    # the strict original Beta 4.4 mono-routing compatibility validator.
    base.validate_beta44_source(beta44_validation_copy(frozen))
    required=[b'FM-1_949',b'BBOY STARTUP 949',b'SEQ DESKTOP PARITY 949',
              b'FM TWO NOTE SEQ 949',b'FM RETRIGGER 9471',b'FM TWO VOICE KEYBED 947',
              b'FM1 FACTORY VOICES 8 946',b'FM HELD NOTE CAPTURE 945',
              b'96 PPQN TRANSPORT',b'CLICK COUNTIN UNDO',b'PITCH TEST',
              b'FM STACK  ',b'FEEDBACK  ',b'FIXED316  ',b'MULTI ALG5']
    missing=[x for x in required if x not in app]
    if missing:raise SystemExit('STOP: required linked markers missing '+str(missing))
    for v in b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: factory VCED data not uniquely linked')
    for item in bank:
        if app.count(item['encoded'])!=1:raise SystemExit('STOP: source bank changed')
    for bad in (b'FM-1_940',b'FM-1_945',b'FM-1_946',b'FM-1_947\x00',b'FM-1_9471',b'usb_update_mode'):
        if bad in app:raise SystemExit('STOP: stale linked ID / forbidden marker '+repr(bad))
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<8192:raise SystemExit('STOP: app tail under 8 KB')
    if build['ram_data_bss']>98304 or build['ram_text']>24576:raise SystemExit('STOP: RAM resource overflow')
    # Beta 4.8's four required FM sequencing entry points must remain as
    # standalone non-inlined functions. Keeping these as visible ELF symbols
    # catches a genuinely disconnected route and avoids false failures when
    # -Os / LTO decides to inline a local helper.
    expected_poly_symbols=('bb48_step_play','bb48_tick_noteoffs',
                           'bb48_record_press','bb48_drive')
    for name in expected_poly_symbols:
        signature='static __attribute__((noinline,used)) void '+name+'('
        if src.count(signature)!=1:
            raise SystemExit('STOP: Beta48 expected retained FM helper missing: '+name)
    symbols=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for symbol in ('bb48_step_play','bb48_tick_noteoffs','bb48_record_press','bb48_drive',
                   'bb440_dispatch_tick','bb440_click_mix_one','bb430_seq_service'):
        if not re.search(r'\b'+symbol+r'$',symbols,re.M):raise SystemExit('STOP: poly sequencer symbol missing '+symbol)
    pkg,meta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta48.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta48_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: preflight rejected build')
    report=[
       'FM-1 B-BOY BETA 4.8 — TWO-NOTE POLYPHONIC SEQUENCER','='*57,'',
       f'Candidate: {out}',f'Identity: {PRODUCT}',f'Package SHA256: {meta["package_sha256"]}',
       f'Package bytes: {meta["package_bytes"]}',f'App bytes: {meta["app_bytes"]} / {meta["app_slot"]}',
       f'Free app tail: {free}',f'RAM data+bss: {build["ram_data_bss"]} / 98304',
       f'RAM flash code: {build["ram_text"]} / 24576',f'Entry point: 0x{build["entry"]:08X}',
       f'Stock SHA256: {meta["stock_sha256"]}',f'SLOOP HAL: {build["sloop_commit"]}', '',
       'NEW: 2-note FM events; independent note gates at 96 PPQN; live two-note capture',
       'NEW: poly FM tick playback on SYNTH, SEQ and non-FM pages',
       'NEW: 2-note step entry/overdub, quantise, undo, HALF and DOUBLE sidecar',
       'UNCHANGED: original factory FM voices, 2-voice MSFA rendering, samples, drums, click',
       'LIMIT: 2 sounding notes maximum; extra notes rejected; desktop ARP/chord modes not yet added',
       'LIMIT: poly-note UI displays a shared edit gate, secondary gate set from live note duration',
       'TEST: record 2 simultaneously; different releases; repeat note and overdub; verify STOP; click',
       'DO NOT FLASH until independent firmware and report review']
    (base.BUILD/'Beta48_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout)
    print('Beta 4.8 candidate:',out)
    print('Upload firmware, Beta48_Build_Report.txt and Beta48_Preflight.txt before flashing.')
    return 0
if __name__=='__main__':raise SystemExit(main())
