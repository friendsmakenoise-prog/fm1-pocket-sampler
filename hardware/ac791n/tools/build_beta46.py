#!/usr/bin/env python3
"""B-Boy FM-1 Hardware Beta 4.6 — eight genuine FM-1 factory patch test voices.

Conservative overlay of Beta 4.5 (known to work on user's hardware).
No changes to timing, recording, sampler audio, drums, OTA/recovery or UI DMA.
This is a fidelity *comparison* pass, not yet a complete DX7/Dexed emulation.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B45_PATH=HERE/'build_beta45.py'
PRODUCT='FM-1_946'
MIN_FREE_APP=8192

if not B45_PATH.is_file():
    raise SystemExit('STOP: Beta 4.5 builder missing; install FIX3 first')
spec=importlib.util.spec_from_file_location('bboy_beta45_known_good',B45_PATH)
if spec is None or spec.loader is None:
    raise SystemExit('STOP: cannot load frozen Beta 4.5 builder')
b45=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b45)
base=b45.b44
fspec=importlib.util.spec_from_file_location('bboy_factory46_bank',HERE/'factory46_bank.py')
if fspec is None or fspec.loader is None:
    raise SystemExit('STOP: factory bank generator missing')
factory=importlib.util.module_from_spec(fspec)
fspec.loader.exec_module(factory)

original_materialise=b45.materialise_beta45


def change_once(src:str,old:str,new:str,why:str)->str:
    c=src.count(old)
    if c!=1: raise SystemExit(f'STOP: Beta 4.6 {why} anchor expected one, found {c}')
    return src.replace(old,new,1)


def patch_factory_sound(src:str)->str:
    if src.count('"BBOY STARTUP 945"')!=1 or src.count('"SEQ DESKTOP PARITY 945"')!=1 or \
       src.count('"FM HELD NOTE CAPTURE 945"')!=1:
        raise SystemExit('STOP: Beta 4.6 expected intact hardware-proven Beta 4.5 identity')
    src=change_once(src,'"BBOY STARTUP 945"','"BBOY STARTUP 946"','startup identity')
    src=change_once(src,'"SEQ DESKTOP PARITY 945"','"SEQ DESKTOP PARITY 946"','sequencer parity identity')
    src=src.replace('FM-1_945','FM-1_946')
    src=change_once(src, 'static volatile uint8_t bb_patch_index;',
        'static volatile uint8_t bb_patch_index;\n'
        '#define BB46_FACTORY_COUNT 8u\n'
        'static volatile uint8_t bb46_factory_index;\n'
        'static const char BB46_FACTORY_MARKER[] __attribute__((used)) = "FM1 FACTORY VOICES 8 946";',
        'factory preset selection state')

    # Keep all five original Beta 3.6 test patches bit-identical. They remain
    # regression anchors and are NOT overwritten with third-party patch data.
    src=change_once(src, 'static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)',
        factory.c_bank()+'\nstatic __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)',
        'factory VCED bank insertion')

    # IMPORTANT: Keep the entire A-E engineering bank *reachable* from the
    # actual audio path.  Merely leaving its C arrays in the source is not
    # enough: the hardware link uses --gc-sections and would discard all five
    # old VCED patches (including the inherited PITCH TEST binary regression
    # marker) if playback only ever references the new factory bank.
    #
    # A valid 0..7 factory selection always plays the authentic factory voice.
    # For an out-of-range volatile selection, use the original diagnostic bank
    # as a safe fallback; no new controls, changes to timing or extra voices.
    # The live reference also preserves the original source bank in the ELF.
    src=change_once(src,
        'bb_msfa_voice_init(&bb_voice, BB_DX7_VOICE_BANK[bb_patch_index], (uint8_t)(53u + key), 100u);',
        'bb_msfa_voice_init(&bb_voice, '
        'bb46_factory_index < BB46_FACTORY_COUNT '
        '? BB46_FACTORY_VCED[bb46_factory_index] '
        ': BB_DX7_VOICE_BANK[bb_patch_index], '
        '(uint8_t)(53u + key), 100u);',
        'next-note patch source with retained A-E diagnostic fallback')

    # Retain frozen A-E selector for inherited validation and update the factory
    # voice selector in parallel from the SAME physical PRESETS encoder steps.
    # No new button assignments or encoder consumption paths are introduced.
    signature='static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps)'
    if src.count(signature)!=1:
        raise SystemExit('STOP: Beta 4.6 patch selector signature changed')
    st=src.index(signature); op=src.index('{',st+len(signature))
    en=base._find_matching_brace(src,op)+1
    block=src[st:en]
    block=change_once(block, 'bb_patch_index = (uint8_t)n;',
        'bb_patch_index = (uint8_t)n;\n'
        '    n=(int32_t)bb46_factory_index + steps;\n'
        '    while (n<0) n+=BB46_FACTORY_COUNT;\n'
        '    while (n>=BB46_FACTORY_COUNT) n-=BB46_FACTORY_COUNT;\n'
        '    bb46_factory_index=(uint8_t)n;',
        'factory preset encoder routing')
    src=src[:st]+block+src[en:]

    sig='static void bb430_render_synth(uint16_t *px,uint32_t sy)'
    if src.count(sig)!=1:
        raise SystemExit('STOP: Beta 4.6 synthesizer UI function changed')
    st=src.index(sig);op=src.index('{',st+len(sig));en=base._find_matching_brace(src,op)+1
    block=src[st:en]
    block=change_once(block,
        'char p[8]="PATCH A"; p[6]=(char)(\'A\'+bb_patch_index);',
        'const char *p=bb46_factory_index < BB46_FACTORY_COUNT '
        '? BB46_FACTORY_NAMES[bb46_factory_index] : "ENGINEERING";',
        'factory patch name UI')
    block=change_once(block, '"PRESETS = PATCH A-E"', '"PRESETS = 8 FACTORY PATCHES"',
                      'preset encoder legend')
    src=src[:st]+block+src[en:]
    if 'FM-1_945' in src or '"BBOY STARTUP 945"' in src or '"SEQ DESKTOP PARITY 945"' in src:
        raise SystemExit('STOP: stale 4.5 application identity after patch')
    if src.count('bb_msfa_voice_init(&bb_voice, bb46_factory_index < BB46_FACTORY_COUNT') != 1 or \
       src.count(': BB_DX7_VOICE_BANK[bb_patch_index]') != 1:
        raise SystemExit('STOP: factory sound routing/diagnostic retention not unique')
    if src.count('"FM1 FACTORY VOICES 8 946"')!=1:
        raise SystemExit('STOP: factory marker missing')
    return src


def materialise_beta46():
    hashes=original_materialise() # Full frozen Beta 4.4 + proven Beta 4.5 source gates
    path=base.GEN/'bboy_beta43.c'
    old=path.read_text()
    after=patch_factory_sound(old)
    drums=base.DRUM['read_bank']()
    base.validate_beta44_retained_payloads(old,after,drums)
    bank=base.SOURCE_BANK()
    # Inherited source-bank validator expects exactly one previous startup
    # marker. Validate all actual source-bank contents through Beta 4.5 adapter.
    b45.validate_beta45_source_bank(after.replace('"BBOY STARTUP 946"','"BBOY STARTUP 945"'),bank)
    frozen=after.replace('"BBOY STARTUP 946"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 946"','"SEQ DESKTOP PARITY 940"').replace('FM-1_946','FM-1_940')
    base.validate_beta44_source(frozen)
    path.write_text(after)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes

base.SEED['materialise_beta43']=materialise_beta46


def promote_linked_identity():
    """Promote EXACT inherited 4.5 required linked-app marker, fail closed."""
    old,new=b'FM-1_945',b'FM-1_946'
    func=base.SEED['build_app']
    code=func.__code__;constants=code.co_consts
    if not {'required_markers','marker_missing'}.issubset(code.co_varnames):
        raise SystemExit('STOP: inherited linked-app validation structure changed')
    if not any(type(c) is str and 'required Beta 4.3.2 markers missing from linked app' in c
               for c in constants):
        raise SystemExit('STOP: inherited linked-app marker error guard changed')
    def members(c): return c if type(c) is tuple else (c,)
    loc=[(i,j) for i,c in enumerate(constants) for j,v in enumerate(members(c))
         if type(v) is bytes and v==old]
    if len(loc)!=1:
        raise SystemExit(f'STOP: Beta 4.6 expected one inherited 945 app identity, found {len(loc)}')
    i,j=loc[0];arr=constants[i]
    values=[v for c in constants for v in members(c) if type(v) is bytes]
    if any(s not in values for s in (b'ota-FM-1_015',b'success')):
        raise SystemExit('STOP: inherited OTA/success marker neighbours missing')
    if type(arr) is tuple and any(s not in arr for s in (b'ota-FM-1_015',b'success')):
        raise SystemExit('STOP: ambiguous inherited marker tuple')
    constants=list(constants)
    if type(arr) is tuple:
        t=list(arr);t[j]=new;constants[i]=tuple(t)
    elif type(arr) is bytes:constants[i]=new
    else:raise SystemExit('STOP: unsupported inherited marker layout')
    patched=code.replace(co_consts=tuple(constants))
    if patched.co_code!=code.co_code or patched.co_names!=code.co_names or patched.co_varnames!=code.co_varnames:
        raise SystemExit('STOP: identity adaptation altered inherited validator logic')
    newfunc=FunctionType(patched,func.__globals__,func.__name__,func.__defaults__,func.__closure__)
    newfunc.__kwdefaults__=func.__kwdefaults__
    newfunc.__annotations__=func.__annotations__.copy()
    base.SEED['build_app']=newfunc

promote_linked_identity()


def main()->int:
    ap=argparse.ArgumentParser()
    ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args()
    stock=args.stock.expanduser().resolve();raw=stock.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: frozen official stock V15 firmware hash mismatch')
    bank=base.SOURCE_BANK()
    factory.validated_voices()
    if base.base.use_docker():
        p=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if p.returncode:raise SystemExit('STOP: Docker Desktop needed for pinned pi32v2 toolchain')

    image,buildmeta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    base.DXBANK['validate_bank_source'](src)
    drums=base.DRUM['read_bank']()
    base.B432_FINAL_DRUM(src,drums)
    b45.validate_beta45_source_bank(src.replace('"BBOY STARTUP 946"','"BBOY STARTUP 945"'),bank)
    source_44=src.replace('"BBOY STARTUP 946"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 946"','"SEQ DESKTOP PARITY 940"').replace('FM-1_946','FM-1_940')
    base.validate_beta44_source(source_44)
    # All five historical diagnostic voices must survive the *linked* image,
    # not just the generated source; otherwise inherited Beta 3.5/3.6 gates
    # (notably PITCH TEST) fail after --gc-sections removes unused arrays.
    for label in (b'PITCH TEST', b'FM STACK  ', b'FEEDBACK  ',
                  b'FIXED316  ', b'MULTI ALG5'):
        if image.count(label) != 1:
            raise SystemExit(f'STOP: retained A-E diagnostic voice lost/duplicated in linked app: {label!r}')
    for marker in (b'BBOY STARTUP 946',b'SEQ DESKTOP PARITY 946',b'FM HELD NOTE CAPTURE 945',
                   b'FM1 FACTORY VOICES 8 946',b'96 PPQN TRANSPORT',b'CLICK COUNTIN UNDO',
                   b'ABC DISTINCT SOURCE BANK',b'ALL PAGE LIVE STRIP UI',b'FM SEQ NOTE GATE EDIT'):
        if marker not in image:
            raise SystemExit(f'STOP: missing linked Beta 4.6 marker {marker!r}')
    for item in bank:
        if image.count(item['encoded'])!=1:
            raise SystemExit(f'STOP: retained sampler source {item["letter"]} lost/duplicated')
    # Each factory voice is embedded once as 155-byte VCED, not merely its name.
    for j,vc in enumerate(factory.validated_voices()):
        if image.count(vc)!=1:
            raise SystemExit(f'STOP: factory VCED {j} missing or duplicated in linked app')
    for bad in (b'FM-1_920',b'FM-1_930',b'FM-1_931',b'FM-1_932',b'FM-1_940',b'FM-1_945',
                b'BBOY STARTUP 940',b'BBOY STARTUP 945',b'usb_update_mode'):
        if bad in image:raise SystemExit(f'STOP: forbidden linked Beta 4.6 marker {bad!r}')
    free=base.base.STOCK_APP_SLOT-len(image)
    if free<MIN_FREE_APP:
        raise SystemExit(f'STOP: Beta 4.6 app tail only {free} bytes; require {MIN_FREE_APP}')
    elf=base.BUILD/'bboy_beta43.elf'
    symbols=base.base.tc('common/bin/objdump','-t',elf)
    for sym in ('bb_chop_trigger','bb903_ui_service','bb430_seq_service','bb430_seq_start',
                'bb430_seq_stop','bb440_click_mix_one','bb440_dispatch_tick','bb440_undo',
                'bb_fm_start_now','bb_fm_note_on','bb_msfa_voice_compute'):
        if not re.search(r'\b'+re.escape(sym)+r'$',symbols,re.M):
            raise SystemExit(f'STOP: linked symbol missing: {sym}')
    fw,meta=base.base.patch_stock_fwsc(raw,image,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta46.fwsc';out.write_bytes(fw)
    preflight=base.HW/'tools'/'preflight.py'
    p=subprocess.run([sys.executable,str(preflight),str(out)],cwd=ROOT,text=True,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (base.BUILD/'Beta46_Preflight.txt').write_text(p.stdout)
    print(p.stdout,end='')
    if p.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: stock/boot preflight rejected Beta 4.6')
    report=[
        'FM-1 B-BOY BETA 4.6 — FACTORY PATCH FIDELITY COMPARISON',
        '=======================================================','',
        f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {meta["package_sha256"]}',
        f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {meta["app_bytes"]} / {meta["app_slot"]}',
        f'Free app tail: {free}',
        f'RAM data+bss: {buildmeta["ram_data_bss"]} / 98304',
        f'RAM flash code: {buildmeta["ram_text"]} / 24576',
        f'Entry point: 0x{buildmeta["entry"]:08X}',
        f'Stock SHA256: {meta["stock_sha256"]}',
        f'SLOOP HAL: {buildmeta["sloop_commit"]}','',
        'SOURCE/SAFETY GATES: PASS — Beta 4.5 and frozen Beta 4.4 bank/sequence/recovery validators',
        'VOICE GATES: PASS — 8 authentic factory packed VMEM->VCED roundtrips and linked-image retention',
        'Controls: HOME > SYNTH; PRESETS cycles 8 factory voice selections; applies next note.',
        'Factory: PIANO 1, ORGAN 1, SYN LEAD 1, SYN PAD 1, GUITAR 1, DS GUITAR1, BASS 1, SYN BASS1','',
        'KNOWN LIMIT: current msfa core does NOT implement full DX7 pitch EG, LFO modulation and controllers.',
        'KNOWN LIMIT: this build tests patch DATA fidelity, not bit-perfect audible engine parity.',
        'KNOWN LIMIT: FM hardware lane remains mono; original diagnostic patches retained unused.',
        'KNOWN LIMIT: patterns volatile, same as Beta 4.5. No project save or VM writes.','',
        'DO NOT FLASH until .fwsc, build report, and preflight are reviewed independently.',
    ]
    (base.BUILD/'Beta46_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print('Beta 4.6 candidate:',out)
    print('DO NOT FLASH; upload Beta46 firmware/build report/preflight for review.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
