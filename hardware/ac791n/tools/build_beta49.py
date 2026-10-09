#!/usr/bin/env python3
"""Beta 4.9 desktop-style Synth Performance over hardware-proven Beta 4.8.

Four play modes, 10 chord definitions + held USER capture, four arp patterns,
five grid rates, 10-100% gate, local/global 96-PPQN clock, dedicated bounded
ARP print lane. Preserves Beta 4.8's existing two-note sequencer.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,re,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B48=HERE/'build_beta48.py'
if not B48.exists():raise SystemExit('STOP: Beta48 FIX5 source required')
spec=importlib.util.spec_from_file_location('bboy_beta48_proven',B48)
b48=importlib.util.module_from_spec(spec);spec.loader.exec_module(b48)
base=b48.base
b47=b48.b47
PRODUCT='FM-1_951'
if len(PRODUCT)!=8:raise SystemExit('STOP: 8-character identity required')
MIN_FREE_APP=8192


def once(src,old,new,why):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta49 {why} source anchor count {n} != 1')
    return src.replace(old,new,1)

def func(src,name,old,new,why):
    if src.count(name)!=1:raise SystemExit(f'STOP: Beta49 {why} signature ambiguous')
    a=src.index(name);o=src.index('{',a+len(name));b=base._find_matching_brace(src,o)+1
    return src[:a]+once(src[a:b],old,new,why)+src[b:]


def patch_beta49(src):
    for marker in ('"BBOY STARTUP 949"','"SEQ DESKTOP PARITY 949"',
                   '"FM TWO NOTE SEQ 949"','"FM RETRIGGER 9471"'):
        if src.count(marker)!=1:raise SystemExit('STOP: Beta49 wrong baseline '+marker)
    src=once(src,'"BBOY STARTUP 949"','"BBOY STARTUP 951"','startup')
    src=once(src,'"SEQ DESKTOP PARITY 949"','"SEQ DESKTOP PARITY 951"','sequencer')
    src=src.replace('FM-1_949','FM-1_951')
    # Before bb48_drive is defined, introduce the performance mapper prototype.
    src=once(src,'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
       'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical);\n'
       'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
       'performance mapper prototype')
    src=func(src,'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)',
       'bb47_poly_keys(bb48_held_physical | bb48_seq_mask);',
       'bb47_poly_keys(bb49_perf_map(bb48_held_physical) | bb48_seq_mask);',
       'map keyboard through desktop mode definitions')
    helpers=(HERE/'beta49'/'performance.inc').read_text()
    src=once(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
       helpers+'\nstatic void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
       'performance engine')
    src=func(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
       '    if (bb440_click_on && ct',
       '    bb49_process_tick(tick);\n    if (bb440_click_on && ct',
       'tick-accurate live and printed arp playback')
    src=func(src,'static __attribute__((noinline,used)) void bb430_seq_stop(void)',
       'bb48_record_cancel(); bb48_seq_reset();',
       'bb48_record_cancel(); bb48_seq_reset(); bb49_perf_reset();',
       'stop resets arp performance')
    # Beta 4.4 clear/undo functions appear BEFORE the performance.inc block.
    # Keep true C11 compatibility: declare every downstream helper before its
    # earliest call, without moving/restructuring any proven SEQ functions.
    forward=(
        'static void bb49_print_clear(void);\n'
        'static void bb49_print_capture_undo(void);\n'
        'static void bb49_print_restore_undo(void);\n'
        'static void bb49_print_step_clear(uint32_t step);\n'
        'static void bb49_print_resize(uint32_t old_period,uint32_t new_period,uint32_t doubling);\n'
    )
    src=once(src,'static void bb440_clear_track(uint32_t track)',
        forward+'static void bb440_clear_track(uint32_t track)',
        'early FM printed-lane helper forward declarations')
    src=func(src,'static void bb440_clear_track(uint32_t track)',
       '    if (track>=BB430_SEQ_TRACKS) return;',
       '    if (track>=BB430_SEQ_TRACKS) return;\n    if(track==BB430_TRACK_FM)bb49_print_clear();',
       'clear printed arp with FM REC take')
    src=func(src,'static void bb440_capture_undo(uint32_t track)',
       '    bb440_undo_valid=1u; bb440_undo_track=(uint8_t)track;',
       '    bb440_undo_valid=1u; bb440_undo_track=(uint8_t)track;\n'
       '    if(track==BB430_TRACK_FM)bb49_print_capture_undo();',
       'save printed lane for undo')
    src=func(src,'static __attribute__((noinline,used)) void bb440_undo(void)',
       '    bb440_undo_valid=0u;',
       '    if(t==BB430_TRACK_FM)bb49_print_restore_undo();\n    bb440_undo_valid=0u;',
       'restore printed lane from undo')
    src=func(src,'static __attribute__((noinline,used)) void bb431_seq_clear_current(void)',
       '    bb440_seq_free[track][step]=0u;',
       '    if(track==BB430_TRACK_FM)bb49_print_step_clear(step);\n'
       '    bb440_seq_free[track][step]=0u;',
       'clear printed events in selected edit cell')
    # The Beta4.4 halve/double function already maintains independent gates.
    src=func(src,'static void bb440_half_double(uint32_t tool)',
       '    len=(uint32_t)bb440_seq_length[t];',
       '    len=(uint32_t)bb440_seq_length[t];oldperiod=bb440_track_period(t);',
       'capture old FM period before resize')
    src=func(src,'static void bb440_half_double(uint32_t tool)',
       '    if (bb440_seq_edit_step[t]>=bb440_seq_length[t])',
       '    if(t==BB430_TRACK_FM)bb49_print_resize(oldperiod,bb440_track_period(t),tool==BB440_TOOL_DOUBLE);\n'
       '    if (bb440_seq_edit_step[t]>=bb440_seq_length[t])',
       'HALF/DOUBLE printed arp events')
    # Record the SAME two expanded pitches heard live in CHORD mode.
    # Helper is after original BB48 store/record declarations (C11 ordering).
    chord_rec=r'''
static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)
{
    uint32_t pressed,mapped,k;
    physical&=BB49_MASK;
    pressed=physical&~bb49_chord_rec_prev;
    bb49_chord_rec_prev=physical;
    if(bb49_mode!=2u)return;
    /* Hold generated notes until the physical root is released. */
    mapped=bb49_two_lowest(bb49_chord_pool(physical));
    bb48_record_release(mapped);
    if(!pressed || bb430_seq_track!=BB430_TRACK_FM)return;
    if(!allow_step &&
        !(bb430_seq_running && bb440_recording_active &&
          bb440_record_track==BB430_TRACK_FM) &&
        !(bb440_rec_mode==BB440_REC_WAIT && !bb430_seq_running))return;
    for(k=0u;k<BB49_NOTES;k++)if(mapped&(1u<<k)){
        bb440_handle_key_event(k);
        bb48_record_press(k);
    }
}
'''
    src=once(src,'static void bb430_seq_keys(uint32_t notes)',
       chord_rec+'\nstatic void bb430_seq_keys(uint32_t notes)',
       'chord recording helper after inherited Beta48 store functions')
    src=func(src,'static void bb430_seq_keys(uint32_t notes)',
       '''        bb48_record_release(notes);
        for(k=0u;k<27u;k++)if(pressed&(1u<<k)){
            bb440_handle_key_event(k);bb48_record_press(k);
        }''',
       '''        if(bb49_mode==2u) bb49_chord_record_route(notes,1u);
        else {
            bb48_record_release(notes);
            for(k=0u;k<27u;k++)if(pressed&(1u<<k)){
                bb440_handle_key_event(k);bb48_record_press(k);
            }
        }''',
       'FM SEQ CHORD records expanded generated notes')
    # Legacy SYNTH no-transport route retains the proven POLY fast path;
    # MONO/CHORD/ARP go through the sequencer-aware two-voice mapper.
    src=func(src,'static void bb430_route_keys(uint32_t notes)',
       '            bb47_poly_keys(notes);',
       '            if(bb49_mode==0u) bb47_poly_keys(notes);\n'
       '            else bb49_stopped_play(notes);',
       'SYNTH stopped keyboard mode route')
    # Record chords while viewing SYNTH, as well as on the FM SEQ page.
    src=func(src,'static void bb430_route_keys(uint32_t notes)',
       '            else bb49_stopped_play(notes);\n        }\n        return;',
       '            else bb49_stopped_play(notes);\n        }\n'
       '        if(bb49_mode==2u)bb49_chord_record_route(notes,0u);\n'
       '        return;',
       'FM chord recording on SYNTH performance page')
    src=func(src,'static void bb430_handle_buttons(uint32_t notes)',
       '    if (p&(1u<<BB430_BTN_SEQ))',
       '''    if(bb430_page==BB430_PAGE_SYNTH){
        if(p&(1u<<BB440_BTN_ARP)){
            fm1_in.pressed&=~(1u<<BB440_BTN_ARP);
            bb49_perf_open^=1u;bb430_mark_page();return;
        }
        if(bb49_perf_open&&(p&(1u<<BB430_BTN_SEL))){
            bb49_capture_chord(fm1_in.notes&BB49_MASK);bb430_mark_page();return;
        }
    }
    if (p&(1u<<BB430_BTN_SEQ))''',
       'SYNTH ARP panel and held chord capture')
    src=func(src,'static void bb430_set_leds(void)',
       'fm1_led_key(BB440_BTN_ARP,bb430_page==BB430_PAGE_SEQ && bb440_click_on);',
       'fm1_led_key(BB440_BTN_ARP,(bb430_page==BB430_PAGE_SEQ && bb440_click_on) || '
       '(bb430_page==BB430_PAGE_SYNTH && bb49_perf_open));',
       'SYNTH ARP button indicator')
    # Beta 4.6 replaced the original `char p[8]="PATCH A"` with a factory
    # VCED name lookup. Assert the current 4.6/4.7/4.8 route, then insert the
    # performance-panel early return WITHOUT replacing the factory name/UI.
    src=func(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
       'const char *p=bb46_factory_index < BB46_FACTORY_COUNT',
       'if(bb49_perf_open){bb49_render_perf(px,sy);return;}\n    '
       'const char *p=bb46_factory_index < BB46_FACTORY_COUNT',
       'desktop-like performance screen')
    # The existing encoder dispatcher is in normal_loop, not SYNTH controls.
    src=func(src,'static void normal_loop(void)',
       'else if (bb430_page==BB430_PAGE_SEQ) bb430_seq_controls(',
       'else if (bb430_page==BB430_PAGE_SYNTH && bb49_perf_open) bb49_perf_controls();\n'
       '        else if (bb430_page==BB430_PAGE_SEQ) bb430_seq_controls(',
       'dedicated performance knob routing')
    src=func(src,'static void normal_loop(void)',
       '        bb430_seq_service(now);',
       '        bb430_seq_service(now);\n        bb49_service_local(now);',
       'stopped ARP 96-PPQN clock')
    for marker in ('"BBOY STARTUP 951"','"SEQ DESKTOP PARITY 951"',
                   '"FM PERFORMANCE CHORD ARP 951"'):
        if src.count(marker)!=1:raise SystemExit('STOP: Beta49 generated marker absent '+marker)
    if 'bb49_process_tick(tick);' not in src or 'bb49_perf_controls();' not in src:
        raise SystemExit('STOP: Beta49 musical routing disconnected')
    return src


def validate_before_legacy(src: str)->str:
    """Compatibility copy ONLY: satisfy Beta48 inherited 949 identity checks."""
    if src.count('"BBOY STARTUP 951"')!=1 or src.count('"FM PERFORMANCE CHORD ARP 951"')!=1:
        raise SystemExit('STOP: Beta49 identity mismatch before validation')
    # Assert the real code calls performance functions, then normalise only
    # its identity. The actual source and firmware use 951.
    for route in ('bb49_perf_map(bb48_held_physical)','bb49_process_tick(tick);',
                  'bb49_perf_controls();','bb49_service_local(now);',
                  'bb49_chord_record_route(notes,1u);',
                  'bb49_chord_record_route(notes,0u);'):
        if route not in src:raise SystemExit('STOP: Beta49 performance route removed: '+route)
    return src.replace('"BBOY STARTUP 951"','"BBOY STARTUP 949"').replace(
        '"SEQ DESKTOP PARITY 951"','"SEQ DESKTOP PARITY 949"').replace('FM-1_951','FM-1_949')


_previous_retained=base.validate_beta44_retained_payloads

def guarded_retained(before,after,drums):
    if '"BBOY STARTUP 951"' not in after:return _previous_retained(before,after,drums)
    return _previous_retained(before,validate_before_legacy(after),drums)

base.validate_beta44_retained_payloads=guarded_retained
_old_patch=b47.patch_poly_source
b47.patch_poly_source=lambda src:patch_beta49(_old_patch(src))


def promote_linked_guard():
    orig=base.SEED['build_app'];code=orig.__code__;const=list(code.co_consts)
    positions=[]
    for i,c in enumerate(const):
        if type(c) is bytes and c==b'FM-1_949':positions.append((i,None))
        elif type(c) is tuple:
            positions.extend((i,j) for j,v in enumerate(c) if type(v) is bytes and v==b'FM-1_949')
    if len(positions)!=1 or 'required_markers' not in code.co_varnames:
        raise SystemExit('STOP: Beta49 inherited 949 link guard mismatch')
    i,j=positions[0]
    if j is None:const[i]=b'FM-1_951'
    else:
        ls=list(const[i]);ls[j]=b'FM-1_951';const[i]=tuple(ls)
    updated=code.replace(co_consts=tuple(const))
    if updated.co_code!=code.co_code or updated.co_names!=code.co_names or updated.co_varnames!=code.co_varnames:
        raise SystemExit('STOP: unsafe 949 linked guard adaptation')
    fn=FunctionType(updated,orig.__globals__,orig.__name__,orig.__defaults__,orig.__closure__)
    fn.__kwdefaults__=orig.__kwdefaults__;base.SEED['build_app']=fn
promote_linked_guard()



def validate_beta49_linked_identity(app:bytes)->None:
    """Validate BOTH physical ID text sites inherited from the proven 4.8 app.

    4.8's linked binary genuinely includes the eight-character marker twice:
    once after 'BETA 4.3.2 ' and once after 'IDENTITY '.  A bare
    app.count(b'FM-1_951') == 1 is therefore an incorrect link check.
    Require each expected entire diagnostic string ONCE, and NO third copy.
    Compare actual linked source ID against both expected contexts.
    """
    expected=(b'BETA 4.3.2 FM-1_951', b'IDENTITY FM-1_951')
    for marker in expected:
        count=app.count(marker)
        if count!=1:
            raise SystemExit('STOP: Beta49 linked app ID context missing/duplicated '
                             +repr(marker)+f' (found {count})')
    count=app.count(b'FM-1_951')
    if count!=2:
        raise SystemExit(f'STOP: Beta49 linked app ID multiplicity {count} != 2')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stock',type=Path,required=True)
    args=parser.parse_args()
    stock=args.stock.expanduser().resolve();raw=stock.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 stock firmware hash mismatch')
    b47.b46.factory.validated_voices()
    if base.base.use_docker():
        cp=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if cp.returncode:raise SystemExit('STOP: Docker Desktop unavailable')
    app,build=base.SEED['build_app']()
    source=(base.GEN/'bboy_beta43.c').read_text()
    checked=validate_before_legacy(source)
    drums=base.DRUM['read_bank']()
    base.DXBANK['validate_bank_source'](source)
    base.B432_FINAL_DRUM(b48.beta44_validation_copy(checked),drums)
    bank=base.SOURCE_BANK()
    b47.b46.b45.validate_beta45_source_bank(source.replace('"BBOY STARTUP 951"','"BBOY STARTUP 945"'),bank)
    legacy=source.replace('"BBOY STARTUP 951"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 951"','"SEQ DESKTOP PARITY 940"').replace('FM-1_951','FM-1_940')
    base.validate_beta44_source(b48.beta44_validation_copy(legacy))
    validate_beta49_linked_identity(app)
    for marker in (b'BBOY STARTUP 951',b'SEQ DESKTOP PARITY 951',
                   b'FM PERFORMANCE CHORD ARP 951',b'FM TWO NOTE SEQ 949',
                   b'FM RETRIGGER 9471',b'FM TWO VOICE KEYBED 947',
                   b'FM1 FACTORY VOICES 8 946',b'FM HELD NOTE CAPTURE 945',
                   b'96 PPQN TRANSPORT',b'CLICK COUNTIN UNDO'):
        if app.count(marker)!=1:raise SystemExit('STOP: missing/nonunique compiled marker '+repr(marker))
    for v in b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: factory voice bank changed')
    for item in bank:
        if app.count(item['encoded'])!=1:raise SystemExit('STOP: retained sampler sample changed')
    if any(x in app for x in (b'FM-1_940',b'FM-1_945',b'FM-1_946',b'FM-1_9471',
                               b'FM-1_949',b'FM-1_950',b'usb_update_mode')):
        raise SystemExit('STOP: stale identity/unsafe marker in linked application')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: insufficient app headroom ({free} bytes)')
    if build['ram_data_bss']>98304 or build['ram_text']>24576:
        raise SystemExit('STOP: RAM region exceeded')
    symbols=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for symbol in ('bb48_step_play','bb48_tick_noteoffs','bb48_drive',
                   'bb440_dispatch_tick','bb430_seq_service','bb49_process_tick','bb49_perf_map'):
        if symbol.startswith('bb49_'):
            if ('static __attribute__((noinline,used)) '+('uint32_t' if symbol.endswith('map') else 'void')+' '+symbol+'(') not in source:
                raise SystemExit('STOP: Beta49 target helper lacks retained linkage '+symbol)
        if not re.search(r'\b'+symbol+r'$',symbols,re.M):
            raise SystemExit('STOP: Beta49 linked symbol absent '+symbol)
    package,meta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta49.fwsc';out.write_bytes(package)
    check=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                         cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta49_Preflight.txt').write_text(check.stdout)
    if check.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: stock boot/recovery preflight failed')
    report=[
        'FM-1 B-BOY BETA 4.9 — DESKTOP SYNTH PERFORMANCE PILOT','='*60,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {meta["package_sha256"]}',f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {build["ram_data_bss"]} / 98304',
        f'RAM flash code: {build["ram_text"]} / 24576',
        f'Entry point: 0x{build["entry"]:08X}',
        f'Stock SHA256: {meta["stock_sha256"]}',f'SLOOP HAL: {build["sloop_commit"]}','',
        'NEW: desktop POLY/MONO/CHORD/ARP + 10 chord types + USER held-key capture',
        'NEW: UP/DOWN/UPDN/RND, five rates, 10%-100% gate, stopped/local arp clock',
        'NEW: printed ARP at 96 PPQN in 256-event tick lane, independent of step cells',
        'NEW: synthesizer performance panel: ARP toggle; K1 mode K2 chord K3 rate K4 gate',
        'FIX4: CHORD REC stores both generated pitches with independent gates from SYNTH and SEQ',
        'FIX5: unique uploader and embedded identity FM-1_951 (from previous FM-1_950)',
        'NEW: PRESETS changes arp pattern; hold 2 keys and press SEL to capture USER shape',
        'LIMIT: max two simultaneous FM voices, chord mode chooses lowest two available notes',
        'LIMIT: chord notes outside 27 hardware keys are dropped; high-root chords may truncate',
        'LIMIT: printed ARP tick lane has a 256-event bounded capacity and one event per tick',
        'UNCHANGED: Beta 4.8 two-note FM sequencer, stock factory patches, A/B/C, drums, click',
        'VERIFY: FM CHORD REC two generated pitches from SYNTH and SEQ, release gates and WAIT',
        'VERIFY: ARP open/close, chords, held capture, local/transport clock and print/overdub',
        'DO NOT FLASH without independent file/recovery and report validation',
    ]
    (base.BUILD/'Beta49_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(check.stdout)
    print('Beta49 firmware candidate:',out)
    print('Upload firmware + Beta49_Build_Report.txt + Beta49_Preflight.txt before flashing')
    return 0
if __name__=='__main__':raise SystemExit(main())
