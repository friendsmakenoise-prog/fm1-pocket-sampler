#!/usr/bin/env python3
"""Beta 5.0 musical note priority over proven Beta 4.9 FIX5.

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
B49=HERE/'build_beta49.py'
if not B49.exists():raise SystemExit('STOP: Beta49 FIX5 source required')
spec=importlib.util.spec_from_file_location('bboy_beta49_proven',B49)
b49=importlib.util.module_from_spec(spec);spec.loader.exec_module(b49)
base=b49.base
b48=b49.b48
b47=b49.b47
PRODUCT='FM-1_952'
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


# ---- Beta 5.0 extension to the hardware-verified Beta 4.9 FIX5 builder ----

def patch_beta50(src):
    for marker in ('"BBOY STARTUP 951"','"SEQ DESKTOP PARITY 951"',
                   '"FM PERFORMANCE CHORD ARP 951"','"FM TWO NOTE SEQ 949"'):
        if src.count(marker)!=1:raise SystemExit('STOP: Beta50 unexpected source baseline '+marker)
    src=once(src,'"BBOY STARTUP 951"','"BBOY STARTUP 952"','5.0 startup')
    src=once(src,'"SEQ DESKTOP PARITY 951"','"SEQ DESKTOP PARITY 952"','5.0 sequencer')
    src=once(src,'"FM PERFORMANCE CHORD ARP 951"','"FM PERFORMANCE CHORD ARP 952"','5.0 performance marker')
    src=src.replace('FM-1_951','FM-1_952')

    sig='static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'
    src=once(src,sig,'static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t seq);\n'+sig,'priority forward declaration')
    src=func(src,sig,
        'bb47_poly_keys(bb49_perf_map(bb48_held_physical) | bb48_seq_mask);',
        'bb47_poly_keys(bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask));',
        'musical two-voice priority routing')
    src=once(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
        (HERE/'beta50/voice_priority.inc').read_text()+
        '\nstatic void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
        'voice priority implementation')

    # The helper below occurs BEFORE the later UI functions. Define the
    # new tool constant before its first use, not at the screen renderer.
    tools='static void bb440_half_double(uint32_t tool)'
    src=once(src,tools,'#define BB50_TOOL_CLEAR 2u\n'+tools,'CLEAR tool enum')
    src=func(src,'static void bb430_seq_controls(uint32_t notes)',
        'if (sel) { bb440_tool=(uint8_t)(sel>0?BB440_TOOL_DOUBLE:BB440_TOOL_HALF); bb431_seq_mark(BB440_INFO_MASK); }',
        'if (sel) { v=(int32_t)bb440_tool+sel; while(v<0)v+=3; bb440_tool=(uint8_t)(v%3); bb431_seq_mark(BB440_INFO_MASK); }',
        'HALF DOUBLE CLEAR selector')
    src=func(src,tools,
        '    len=(uint32_t)bb440_seq_length[t];oldperiod=bb440_track_period(t);',
        '''    if(tool==BB50_TOOL_CLEAR){
        bb440_capture_undo(t);bb440_clear_track(t);
        if(t==BB430_TRACK_FM){bb48_seq_mask=0u;bb48_drive(bb48_held_physical);}
        bb440_tools_open=0u;
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));return;
    }
    len=(uint32_t)bb440_seq_length[t];oldperiod=bb440_track_period(t);''',
        'undoable selected-track CLEAR includes printed arp')
    src=func(src,'static void bb430_render_seq(uint16_t *px,uint32_t sy)',
        'bb440_tool==BB440_TOOL_HALF?"HALF":"DOUBLE"',
        'bb440_tool==BB440_TOOL_HALF?"HALF":(bb440_tool==BB440_TOOL_DOUBLE?"DOUBLE":"CLEAR TRACK")',
        'CLEAR TRACK in SEQ tool display')
    # The inherited 5x7 glyph renderer skips J on the performance screen.
    # Correct it locally, leaving all older global text/graphics unchanged.
    src=func(src,'static void bb49_render_perf(uint16_t *px,uint32_t sy)',
        '    bb903_text(px,sy,8u,83u,"CHORD",BB_DIM,1);bb903_text(px,sy,65u,83u,bb49_chords[bb49_chord],BB_WHITE,2);',
        '''    bb903_text(px,sy,8u,83u,"CHORD",BB_DIM,1);bb903_text(px,sy,65u,83u,bb49_chords[bb49_chord],BB_WHITE,2);
    if(bb49_chord==1u || bb49_chord==4u){
        static const uint8_t J[7]={7u,2u,2u,2u,18u,18u,12u};
        uint32_t r,c;
        for(r=0u;r<7u;r++)for(c=0u;c<5u;c++)
            if(J[r]&(1u<<(4u-c)))
                bb903_rect(px,sy,89u+c*2u,83u+r*2u,2u,2u,BB_WHITE);
    }''',
        'performance MAJOR and MAJ7 letter J')
    for mark in ('"BBOY STARTUP 952"','"SEQ DESKTOP PARITY 952"',
                 '"FM PERFORMANCE CHORD ARP 952"','"FM VOICE PRIORITY CLEAR 952"'):
        if src.count(mark)!=1:raise SystemExit('STOP: 5.0 marker missing '+mark)
    return src


def legacy50(src):
    """Validate new wiring; adapt only disposable legacy validator source."""
    if src.count('"BBOY STARTUP 952"')!=1 or src.count('"FM VOICE PRIORITY CLEAR 952"')!=1:
        raise SystemExit('STOP: 5.0 source identity missing')
    for need in ('bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask)',
                 'bb49_chord_record_route(notes,1u);','bb49_chord_record_route(notes,0u);',
                 'bb49_process_tick(tick);','bb49_perf_controls();',
                 'bb440_capture_undo(t);bb440_clear_track(t);',
                 'if(track==BB430_TRACK_FM)bb49_print_clear();'):
        if need not in src:raise SystemExit('STOP: 5.0 retained route missing '+need)
    return src.replace('"BBOY STARTUP 952"','"BBOY STARTUP 951"').replace(
        '"SEQ DESKTOP PARITY 952"','"SEQ DESKTOP PARITY 951"').replace(
        '"FM PERFORMANCE CHORD ARP 952"','"FM PERFORMANCE CHORD ARP 951"').replace('FM-1_952','FM-1_951')


_old_retained50=base.validate_beta44_retained_payloads

def guarded_retained50(before,after,drums):
    if '"BBOY STARTUP 952"' not in after:return _old_retained50(before,after,drums)
    return _old_retained50(before,legacy50(after),drums)

base.validate_beta44_retained_payloads=guarded_retained50
_old_patch50=b47.patch_poly_source
b47.patch_poly_source=lambda src:patch_beta50(_old_patch50(src))


def promote_link_guard_50():
    original=base.SEED['build_app'];code=original.__code__;constants=list(code.co_consts)
    matches=[]
    for i,c in enumerate(constants):
        if type(c) is bytes and c==b'FM-1_951':matches.append((i,None))
        elif type(c) is tuple:
            matches.extend((i,j) for j,v in enumerate(c) if type(v) is bytes and v==b'FM-1_951')
    if len(matches)!=1 or 'required_markers' not in code.co_varnames:
        raise SystemExit('STOP: 5.0 inherited 4.9 link guard mismatch')
    i,j=matches[0]
    if j is None:constants[i]=b'FM-1_952'
    else:
        xs=list(constants[i]);xs[j]=b'FM-1_952';constants[i]=tuple(xs)
    patched=code.replace(co_consts=tuple(constants))
    if (patched.co_code!=code.co_code or patched.co_names!=code.co_names or
        patched.co_varnames!=code.co_varnames):
        raise SystemExit('STOP: 5.0 link guard adapter changed checks')
    fn=FunctionType(patched,original.__globals__,original.__name__,original.__defaults__,original.__closure__)
    fn.__kwdefaults__=original.__kwdefaults__
    base.SEED['build_app']=fn

promote_link_guard_50()


def validate_identity_50(app):
    for marker in (b'BETA 4.3.2 FM-1_952',b'IDENTITY FM-1_952'):
        if app.count(marker)!=1:raise SystemExit('STOP: Beta50 compiled identity '+repr(marker))
    if app.count(b'FM-1_952')!=2:raise SystemExit('STOP: wrong compiled 952 multiplicity')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official stock V15 firmware hash mismatch')
    b47.b46.factory.validated_voices()
    if base.base.use_docker():
        ck=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if ck.returncode:raise SystemExit('STOP: Docker Desktop needed')
    app,build=base.SEED['build_app']()
    source=(base.GEN/'bboy_beta43.c').read_text()
    checked=legacy50(source)
    drums=base.DRUM['read_bank']()
    base.DXBANK['validate_bank_source'](source)
    base.B432_FINAL_DRUM(b48.beta44_validation_copy(checked),drums)
    bank=base.SOURCE_BANK()
    b47.b46.b45.validate_beta45_source_bank(source.replace('"BBOY STARTUP 952"','"BBOY STARTUP 945"'),bank)
    legacy=source.replace('"BBOY STARTUP 952"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 952"','"SEQ DESKTOP PARITY 940"').replace('FM-1_952','FM-1_940')
    base.validate_beta44_source(b48.beta44_validation_copy(legacy))
    validate_identity_50(app)
    for marker in (b'BBOY STARTUP 952',b'SEQ DESKTOP PARITY 952',
                   b'FM PERFORMANCE CHORD ARP 952',b'FM VOICE PRIORITY CLEAR 952',
                   b'FM TWO NOTE SEQ 949',b'FM RETRIGGER 9471',b'FM TWO VOICE KEYBED 947',
                   b'FM1 FACTORY VOICES 8 946',b'FM HELD NOTE CAPTURE 945',
                   b'96 PPQN TRANSPORT',b'CLICK COUNTIN UNDO'):
        if app.count(marker)!=1:raise SystemExit('STOP: missing linked marker '+repr(marker))
    for voice in b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory voice data changed')
    for item in bank:
        if app.count(item['encoded'])!=1:raise SystemExit('STOP: sampler bank changed')
    if any(bad in app for bad in (b'FM-1_940',b'FM-1_945',b'FM-1_946',b'FM-1_9471',
                                  b'FM-1_949',b'FM-1_950',b'FM-1_951',b'usb_update_mode')):
        raise SystemExit('STOP: stale identity or unsafe ROM entry')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<8192:raise SystemExit('STOP: 5.0 app reserve '+str(free)+' bytes (need 8192)')
    if build['ram_data_bss']>98304 or build['ram_text']>24576:
        raise SystemExit('STOP: 5.0 RAM limit exceeded')
    symbols=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for name in ('bb48_step_play','bb48_tick_noteoffs','bb48_drive','bb49_process_tick',
                 'bb49_perf_map','bb50_priority_mask','bb430_seq_service','bb440_dispatch_tick'):
        if not re.search(r'\b'+re.escape(name)+r'$',symbols,re.M):
            raise SystemExit('STOP: 5.0 linked helper missing '+name)
    pkg,meta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta50.fwsc';out.write_bytes(pkg)
    check=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                         cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta50_Preflight.txt').write_text(check.stdout)
    if check.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: recovery/boot preflight failed')
    report=['FM-1 B-BOY BETA 5.0 — TWO-VOICE PRIORITY + CLEAR TRACK','='*57,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {meta["package_sha256"]}',f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {build["ram_data_bss"]} / 98304',
        f'RAM flash code: {build["ram_text"]} / 24576',
        f'Entry point: 0x{build["entry"]:08X}',f'Stock SHA256: {meta["stock_sha256"]}',
        f'SLOOP HAL: {build["sloop_commit"]}','',
        'NEW: musical 2-voice admission picks newest note instead of rejecting busy third',
        'NEW: protects one held physical bass/root where possible',
        'UNCHANGED: proven 4.7.1 release-tail fade and voice synthesis',
        'NEW: undoable CLEAR TRACK via SEQ tools (long GLO, SELECT, short SEL)',
        'NEW: visible J glyph for MAJOR/MAJ7 on performance panel',
        'RETAINED: 4.9 FIX5 chord/arp/96 PPQN printed lane, 4.8 sequencer',
        'LIMIT: two voices, no third simultaneous tone; test clicking and masking',
        'DO NOT FLASH before independent firmware report and preflight review']
    (base.BUILD/'Beta50_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(check.stdout)
    print('Beta50 candidate:',out)
    print('Upload firmware, Beta50_Build_Report.txt, Beta50_Preflight.txt before flashing')
    return 0
if __name__=='__main__':raise SystemExit(main())
