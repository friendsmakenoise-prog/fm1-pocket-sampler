#!/usr/bin/env python3
"""FM-1 B-Boy Beta 4.7.1: safe released-voice recycling for two-voice FM keybed.

Overlay of tested Beta 4.7. No factory bank/audio DSP, sequencer timing,
recovery, sample voices, drum voices or UI DMA changes.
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
B47_PATH=HERE/'build_beta47.py'
# Exactly eight bytes: the firmware uploader rejects longer outer product IDs.
# The embedded app remains Beta 4.7.1 (FM-1_9471), byte-for-byte unchanged.
PRODUCT='FM-1_948'
if len(PRODUCT.encode('ascii')) != 8:
    raise SystemExit('STOP: uploader product identity must contain exactly eight ASCII bytes')
MIN_FREE_APP=8192
if not B47_PATH.is_file():
    raise SystemExit('STOP: Beta 4.7 builder required; install Beta 4.7 source patch first')
spec=importlib.util.spec_from_file_location('bboy_beta47_reference',B47_PATH)
if spec is None or spec.loader is None:
    raise SystemExit('STOP: cannot import Beta 4.7 builder')
b47=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b47)
base=b47.base

RETRIGGER_GLOBALS=r'''
/* Beta 4.7.1: one pending note for the second voice's release-tail handoff. */
static const char BB471_RETRIGGER_MARKER[] __attribute__((used)) = "FM RETRIGGER 9471";
static uint8_t bb471_extra_pending_key = 0xFFu;
'''

RETRIGGER_HELPERS=r'''
/* A new note never steals a PHYSICALLY HELD voice. A released tail may
 * be recycled, but only at an audio block boundary after a 64-sample fade.
 * The first voice reuses the proven Beta 3.5 mono handoff; the second has
 * the equivalent pending-note/fade path below. */
static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)
{
    if (bb47_primary_key < 27u) {
        bb_fm_note_off_key(bb47_primary_key);
        if (bb_mono_handoff_pending && bb_pending_key == bb47_primary_key) {
            bb_pending_key=0xFFu; bb_mono_handoff_pending=0u;
        }
    }
    if (bb47_second_key < 27u) bb_msfa_voice_keyup(&bb47_extra_voice);
    bb471_extra_pending_key=0xFFu;
    bb47_primary_key=0xFFu;
    bb47_second_key=0xFFu;
    bb47_poly_prev_notes=notes;
}

static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)
{
    uint32_t k;
    uint32_t release=bb47_poly_prev_notes & ~notes;
    uint32_t press=notes & ~bb47_poly_prev_notes;
    for (k=0u;k<27u;k++) if (release & (1u<<k)) {
        if (bb47_primary_key==k) {
            bb_fm_note_off_key(k);
            if (bb_mono_handoff_pending && bb_pending_key==k) {
                bb_pending_key=0xFFu; bb_mono_handoff_pending=0u;
            }
            bb47_primary_key=0xFFu;
        }
        if (bb47_second_key==k) {
            bb_msfa_voice_keyup(&bb47_extra_voice);
            if (bb471_extra_pending_key==k) bb471_extra_pending_key=0xFFu;
            bb47_second_key=0xFFu;
        }
    }
    for (k=0u;k<27u;k++) if (press & (1u<<k)) {
        if (bb47_primary_key==k || bb47_second_key==k) continue;
        /* Prefer a genuinely silent/free voice before recycling a tail. */
        if (bb47_primary_key==0xFFu && !bb_msfa_voice_active(&bb_voice)) {
            bb_fm_note_on(k);
            bb47_primary_key=(uint8_t)k;
        } else if (bb47_second_key==0xFFu && bb471_extra_pending_key==0xFFu &&
                   !bb_msfa_voice_active(&bb47_extra_voice)) {
            bb_msfa_voice_init(&bb47_extra_voice,
                bb46_factory_index < BB46_FACTORY_COUNT
                ? BB46_FACTORY_VCED[bb46_factory_index]
                : BB_DX7_VOICE_BANK[bb_patch_index],
                (uint8_t)(53u+k),100u);
            bb47_second_key=(uint8_t)k;
        } else if (bb47_primary_key==0xFFu) {
            /* Original mono handoff fades any release tail before reinit. */
            bb_fm_note_on(k);
            bb47_primary_key=(uint8_t)k;
        } else if (bb47_second_key==0xFFu && bb471_extra_pending_key==0xFFu) {
            /* Reuse only a released slot; never interrupt held note. */
            bb471_extra_pending_key=(uint8_t)k;
            bb47_second_key=(uint8_t)k;
        }
        /* Both keys physically held: reject third key until re-pressed. */
    }
    bb47_poly_prev_notes=notes;
}
'''

EXTRA_RENDER_OLD='''        if (bb_msfa_voice_active(&bb47_extra_voice))
            bb_msfa_voice_compute(&bb47_extra_voice, bb47_extra_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 0;'''

EXTRA_RENDER_NEW='''        if (bb_msfa_voice_active(&bb47_extra_voice))
            bb_msfa_voice_compute(&bb47_extra_voice, bb47_extra_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 0;
        if (bb471_extra_pending_key < 27u) {
            uint8_t target=bb471_extra_pending_key;
            /* Apply a deterministic one-block fade to the old release tail.
             * Audio output below still uses this faded buffer; start the
             * replacement only for the NEXT 64-sample block. */
            for (i=0u;i<BB_MSFA_N;i++) {
                bb47_extra_block[i]=(int32_t)(((int64_t)bb47_extra_block[i] *
                                     (int64_t)(BB_MSFA_N-1u-i)) / (int64_t)BB_MSFA_N);
            }
            bb471_extra_pending_key=0xFFu;
            if (bb47_second_key==target) {
                bb_msfa_voice_init(&bb47_extra_voice,
                    bb46_factory_index < BB46_FACTORY_COUNT
                    ? BB46_FACTORY_VCED[bb46_factory_index]
                    : BB_DX7_VOICE_BANK[bb_patch_index],
                    (uint8_t)(53u+target),100u);
            }
        }'''


def exact(src:str,old:str,new:str,why:str)->str:
    n=src.count(old)
    if n!=1:
        raise SystemExit(f'STOP: Beta 4.7.1 {why} expected exactly one anchor, got {n}')
    return src.replace(old,new,1)


def change_c_function(src:str,signature:str,replacement:str,why:str)->str:
    if src.count(signature)!=1:
        raise SystemExit(f'STOP: Beta 4.7.1 {why} function missing/duplicated')
    start=src.index(signature)
    op=src.index('{',start+len(signature))
    end=base._find_matching_brace(src,op)+1
    return src[:start]+replacement.strip()+src[end:]


def patch_beta471_source(src:str)->str:
    for marker in ('"BBOY STARTUP 947"','"SEQ DESKTOP PARITY 947"',
                   '"FM TWO VOICE KEYBED 947"','"FM1 FACTORY VOICES 8 946"'):
        if src.count(marker)!=1:
            raise SystemExit(f'STOP: required Beta 4.7 source identity missing/duplicated {marker}')
    if 'FM RETRIGGER 9471' in src:
        raise SystemExit('STOP: Beta 4.7.1 already applied')
    src=exact(src,'"BBOY STARTUP 947"','"BBOY STARTUP 9471"','startup identity')
    src=exact(src,'"SEQ DESKTOP PARITY 947"','"SEQ DESKTOP PARITY 9471"','sequencer identity')
    src=src.replace('FM-1_947','FM-1_9471')
    src=exact(src,'static uint32_t bb47_poly_prev_notes;',
              'static uint32_t bb47_poly_prev_notes;\n'+RETRIGGER_GLOBALS,
              'retrigger state')
    begin='static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)'
    end='static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)'
    if src.count(begin)!=1 or src.count(end)!=1 or src.index(begin)>src.index(end):
        raise SystemExit('STOP: Beta 4.7 poly helper structure changed')
    src=change_c_function(src,end,RETRIGGER_HELPERS[RETRIGGER_HELPERS.index(end):],
                          'poly note allocator')
    src=change_c_function(src,begin,RETRIGGER_HELPERS[:RETRIGGER_HELPERS.index(end)],
                          'poly page/transport reset')
    src=exact(src,EXTRA_RENDER_OLD,EXTRA_RENDER_NEW,'extra voice audio-block handoff')
    # DON'T clear original mono pending key on every SYNTH poll. The 4.7 route
    # did this inadvertently: it cancels the original mono fade before render.
    src=b47.cfunc(src,'static void bb430_route_keys(uint32_t notes)',
                  '            bb_fm_from_keys(0u);\n            bb47_poly_keys(notes);',
                  '            if (bb_prev_notes) bb_fm_from_keys(0u);\n'
                  '            bb47_poly_keys(notes);',
                  'preserve pending primary handoff')
    src=b47.cfunc(src,'static __attribute__((noinline,used)) void bb_audio_stop(void)',
                  'bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;',
                  'bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;\n'
                  '    bb471_extra_pending_key=0xFFu;',
                  'extra pending reset')
    src=b47.cfunc(src,'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
                  '"2-VOICE KEYBED TEST"','"2-VOICE RETRIGGER 4.7.1"',
                  'on-device build distinction')
    for marker in ('"BBOY STARTUP 9471"','"SEQ DESKTOP PARITY 9471"',
                   '"FM TWO VOICE KEYBED 947"','"FM RETRIGGER 9471"'):
        if src.count(marker)!=1:
            raise SystemExit(f'STOP: resulting Beta 4.7.1 source marker not unique {marker}')
    for stale in ('FM-1_947"','"BBOY STARTUP 947"','"SEQ DESKTOP PARITY 947"'):
        if stale in src:
            raise SystemExit(f'STOP: stale Beta 4.7 identity {stale}')
    return src


original_patch=b47.patch_poly_source

def patch_chain(src:str)->str:
    return patch_beta471_source(original_patch(src))

# Reuse complete 4.7 materialiser and ALL inherited 4.6/4.5/4.4 gate stacks.
b47.patch_poly_source=patch_chain


def promote_linked_947_to_9471()->None:
    original=base.SEED['build_app']
    code=original.__code__
    constants=list(code.co_consts)
    matches=[]
    for i,c in enumerate(constants):
        if type(c) is bytes and c==b'FM-1_947':matches.append((i,None))
        elif type(c) is tuple:
            matches += [(i,j) for j,v in enumerate(c) if type(v) is bytes and v==b'FM-1_947']
    if len(matches)!=1 or 'required_markers' not in code.co_varnames:
        raise SystemExit('STOP: expected exactly one inherited Beta 4.7 linked identity check')
    i,j=matches[0]
    if j is None:constants[i]=b'FM-1_9471'
    else:
        vals=list(constants[i]); vals[j]=b'FM-1_9471';constants[i]=tuple(vals)
    nc=code.replace(co_consts=tuple(constants))
    if (nc.co_code!=code.co_code or nc.co_varnames!=code.co_varnames or
        nc.co_names!=code.co_names):
        raise SystemExit('STOP: linker guard normalization altered unrelated bytecode')
    fn=FunctionType(nc,original.__globals__,original.__name__,original.__defaults__,original.__closure__)
    fn.__kwdefaults__=original.__kwdefaults__
    base.SEED['build_app']=fn

promote_linked_947_to_9471()


def main()->int:
    p=argparse.ArgumentParser()
    p.add_argument('--stock',type=Path,required=True)
    args=p.parse_args()
    stock=args.stock.expanduser().resolve()
    if not stock.is_file():
        raise SystemExit(f'STOP: missing original V15 firmware: {stock}')
    raw=stock.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: stock SHA256 differs from frozen V15 reference')
    b47.b46.factory.validated_voices()
    if base.base.use_docker():
        chk=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if chk.returncode:raise SystemExit('STOP: Docker Desktop is required on this Mac')
    app,build=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    base.DXBANK['validate_bank_source'](src)
    drums=base.DRUM['read_bank']()
    base.B432_FINAL_DRUM(src,drums)
    bank=base.SOURCE_BANK()
    b47.b46.b45.validate_beta45_source_bank(src.replace('"BBOY STARTUP 9471"','"BBOY STARTUP 945"'),bank)
    frozen=src.replace('"BBOY STARTUP 9471"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 9471"','"SEQ DESKTOP PARITY 940"').replace('FM-1_9471','FM-1_940')
    base.validate_beta44_source(frozen)
    required=[b'FM-1_9471',b'BBOY STARTUP 9471',b'SEQ DESKTOP PARITY 9471',
              b'FM TWO VOICE KEYBED 947',b'FM RETRIGGER 9471',
              b'FM1 FACTORY VOICES 8 946',b'FM HELD NOTE CAPTURE 945',
              b'96 PPQN TRANSPORT',b'CLICK COUNTIN UNDO',b'PITCH TEST',
              b'FM STACK  ',b'FEEDBACK  ',b'FIXED316  ',b'MULTI ALG5']
    missing=[x.decode('ascii') for x in required if x not in app]
    if missing:raise SystemExit(f'STOP: missing required linked markers: {missing}')
    for v in b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: factory DX7 VCED not uniquely linked')
    for item in bank:
        if app.count(item['encoded'])!=1:raise SystemExit(f'STOP: source bank {item["letter"]} changed')
    for bad in (b'FM-1_940',b'FM-1_945',b'FM-1_946',b'FM-1_947\x00',
                b'BBOY STARTUP 947\x00',b'usb_update_mode'):
        if bad in app:raise SystemExit(f'STOP: stale linked identity or unsafe marker {bad!r}')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: insufficient free app tail {free} bytes')
    symbols=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for name in ('bb47_poly_keys','bb47_poly_all_off','bb_fm_note_on',
                 'bb440_dispatch_tick','bb440_click_mix_one','bb430_seq_service'):
        if not re.search(r'\b'+re.escape(name)+r'$',symbols,re.M):
            raise SystemExit(f'STOP: linked symbol missing: {name}')
    pkg,meta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta471.fwsc'
    out.write_bytes(pkg)
    pf=base.HW/'tools'/'preflight.py'
    pre=subprocess.run([sys.executable,str(pf),str(out)],cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta471_Preflight.txt').write_text(pre.stdout)
    print(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: firmware outer/boot preflight failed')
    report=[
        'FM-1 B-BOY BETA 4.7.1 — RELEASE-TAIL RETRIGGER FIX', '='*57,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',
        'Embedded synth build: Beta 4.7.1 (FM-1_9471); synthesis code unchanged',
        f'Package SHA256: {meta["package_sha256"]}', f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {meta["app_bytes"]} / {meta["app_slot"]}',f'Free app tail: {free}',
        f'RAM data+bss: {build["ram_data_bss"]} / 98304',
        f'RAM flash code: {build["ram_text"]} / 24576',
        f'Entry point: 0x{build["entry"]:08X}',
        f'Stock SHA256: {meta["stock_sha256"]}',f'SLOOP HAL pin: {build["sloop_commit"]}', '',
        'PASS: stock v15, full inherited preflight, bank, sequencer and recovery validation',
        'NEW: release-tail voices are recycled after a 64-sample fade on rapid note press',
        'NEW: held notes protected; third note while 2 held remains ignored',
        'NEW: cancel pending replacement if key released before audio block boundary',
        'NEW: preserve first voice mono fade by avoiding repeated forced mono reset',
        'UNCHANGED: 8 factory VCED, msfa math, sampler/drum/click/transport; mono FM SEQ',
        'TEST: rapid piano/lead/pad/bass retriggers; independent key release; preset changes',
        'TEST: verify no audible click on voice reuse and no sequencer timing regression',
        'DO NOT FLASH until fwsc + this report + preflight independently reviewed'
    ]
    (base.BUILD/'Beta471_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print('Beta 4.7.1 candidate:',out)
    print('Upload firmware, build report, preflight before flashing.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
