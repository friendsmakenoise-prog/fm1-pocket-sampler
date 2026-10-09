#!/usr/bin/env python3
"""FM-1 B-Boy Beta 4.7: conservative two-voice live keyboard pilot.

Extends the hardware-tested Beta 4.6 builder without modifying its files.
The FM sequencer still records a single note per step; polyphony in this
release is intentionally keyboard audition only, with transport stopped.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
B46_PATH = HERE / 'build_beta46.py'
PRODUCT = 'FM-1_947'
MIN_FREE_APP = 8192

if not B46_PATH.is_file():
    raise SystemExit('STOP: Beta 4.6 FIX1 builder is required')
spec = importlib.util.spec_from_file_location('bboy_beta46_proven', B46_PATH)
if spec is None or spec.loader is None:
    raise SystemExit('STOP: cannot load Beta 4.6 builder')
b46 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b46)
base = b46.base


def once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f'STOP: Beta 4.7 {why}: expected one source anchor; found {n}')
    return src.replace(old, new, 1)


def cfunc(src: str, signature: str, old: str, new: str, why: str) -> str:
    if src.count(signature) != 1:
        raise SystemExit(f'STOP: Beta 4.7 {why}: missing/duplicate function signature')
    start = src.index(signature)
    op = src.index('{', start + len(signature))
    end = base._find_matching_brace(src, op) + 1
    block = once(src[start:end], old, new, why)
    return src[:start] + block + src[end:]


POLY_GLOBALS = r'''
/* Beta 4.7: second MSFA voice, serially rendered through the existing core.
 * No new oscillator math, patch changes, DMA buffers or audio clocks.
 */
static const char BB47_POLY_MARKER[] __attribute__((used)) = "FM TWO VOICE KEYBED 947";
static bb_msfa_voice_t bb47_extra_voice;
static int32_t bb47_extra_block[BB_MSFA_N];
static uint8_t bb47_primary_key = 0xFFu;
static uint8_t bb47_second_key = 0xFFu;
static uint32_t bb47_poly_prev_notes;
'''

POLY_HELPERS = r'''
/* Two independent note envelopes while on SYNTH with transport stopped.
 * The original monophonic FM sequencer/held-note recorder stays unchanged.
 * IMPORTANT: don't steal a releasing voice: a hard reinitialisation of an
 * audible MSFA voice can click. A third held key is ignored until re-pressed.
 */
static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)
{
    if (bb47_primary_key < 27u) bb_fm_note_off_key(bb47_primary_key);
    if (bb47_second_key < 27u) bb_msfa_voice_keyup(&bb47_extra_voice);
    bb47_primary_key = 0xFFu;
    bb47_second_key = 0xFFu;
    bb47_poly_prev_notes = notes;
}

static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)
{
    uint32_t k;
    uint32_t release = bb47_poly_prev_notes & ~notes;
    uint32_t press = notes & ~bb47_poly_prev_notes;
    for (k = 0u; k < 27u; k++) if (release & (1u << k)) {
        if (bb47_primary_key == k) {
            bb_fm_note_off_key(k);
            bb47_primary_key = 0xFFu;
        }
        if (bb47_second_key == k) {
            bb_msfa_voice_keyup(&bb47_extra_voice);
            bb47_second_key = 0xFFu;
        }
    }
    for (k = 0u; k < 27u; k++) if (press & (1u << k)) {
        if (bb47_primary_key == k || bb47_second_key == k) continue;
        if (bb47_primary_key == 0xFFu && !bb_msfa_voice_active(&bb_voice)) {
            /* Never enter the original mono handoff from a sounding voice. */
            bb_fm_note_on(k);
            bb47_primary_key = (uint8_t)k;
        } else if (bb47_second_key == 0xFFu &&
                   !bb_msfa_voice_active(&bb47_extra_voice)) {
            bb_msfa_voice_init(&bb47_extra_voice,
                bb46_factory_index < BB46_FACTORY_COUNT
                ? BB46_FACTORY_VCED[bb46_factory_index]
                : BB_DX7_VOICE_BANK[bb_patch_index],
                (uint8_t)(53u + k), 100u);
            bb47_second_key = (uint8_t)k;
        }
    }
    bb47_poly_prev_notes = notes;
}
'''


def patch_poly_source(src: str) -> str:
    # Fail closed if applied to an unexpected Beta 4.6 snapshot.
    for marker in ('"BBOY STARTUP 946"', '"SEQ DESKTOP PARITY 946"',
                   '"FM1 FACTORY VOICES 8 946"', '"FM HELD NOTE CAPTURE 945"'):
        if src.count(marker) != 1:
            raise SystemExit(f'STOP: source is not the proven Beta 4.6 baseline: {marker}')
    if 'FM-1_945' in src or 'FM-1_940' in src or 'FM TWO VOICE KEYBED 947' in src:
        raise SystemExit('STOP: stale or already-patched application source')

    src = once(src, '"BBOY STARTUP 946"', '"BBOY STARTUP 947"', 'startup marker')
    src = once(src, '"SEQ DESKTOP PARITY 946"', '"SEQ DESKTOP PARITY 947"', 'sequencer marker')
    src = src.replace('FM-1_946', 'FM-1_947')
    src = once(src, 'static bb_msfa_voice_t bb_voice;',
               'static bb_msfa_voice_t bb_voice;\n' + POLY_GLOBALS,
               'second voice allocation')
    src = once(src, 'static uint32_t bb_first_key(uint32_t bits)',
               POLY_HELPERS + '\nstatic uint32_t bb_first_key(uint32_t bits)',
               'poly key allocator insertion')

    # MSFA core uses shared operator scratch, so render each voice IN SERIES,
    # not concurrently. Add samples in 64-bit space before the old output shift.
    src = cfunc(src, 'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)',
        'else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;',
        'else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;\n'
        '        if (bb_msfa_voice_active(&bb47_extra_voice))\n'
        '            bb_msfa_voice_compute(&bb47_extra_voice, bb47_extra_block);\n'
        '        else for (i = 0; i < BB_MSFA_N; i++) bb47_extra_block[i] = 0;',
        'extra MSFA block render')
    src = cfunc(src, 'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)',
        'int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;',
        'int32_t s = (int32_t)((((int64_t)bb_msfa_block[i]) +\n'
        '                           (int64_t)bb47_extra_block[i]) >> BB_MSFA_OUTPUT_SHIFT);',
        'safe two-voice summation')

    # Suppress stale held notes when navigating between pages, preserving
    # the existing full note-off and UI event edge logic.
    src = cfunc(src, 'static void bb430_silence_input_edges(uint32_t notes)',
        '    bb_fm_from_keys(0u);',
        '    bb_fm_from_keys(0u);\n    bb47_poly_all_off(notes);',
        'page-change poly note-off')
    src = cfunc(src, 'static void bb430_route_keys(uint32_t notes)',
        'bb_sample_from_keys(0u); bb_fm_from_keys(notes); return;',
        'bb_sample_from_keys(0u);\n'
        '        if (bb430_seq_running) {\n'
        '            bb47_poly_all_off(notes);\n'
        '            bb_fm_from_keys(notes);\n'
        '        } else {\n'
        '            bb_fm_from_keys(0u);\n'
        '            bb47_poly_keys(notes);\n'
        '        }\n'
        '        return;',
        'transport-safe SYNTH keyboard route')
    src = cfunc(src, 'static void bb430_render_synth(uint16_t *px,uint32_t sy)',
        '"27-KEY FM PERFORMANCE"',
        '"2-VOICE KEYBED TEST"',
        'SYNTH poly status label')
    src = cfunc(src, 'static __attribute__((noinline,used)) void bb_audio_stop(void)',
        'for (i = 0; i < sizeof(bb_voice); i++) ((uint8_t *)&bb_voice)[i] = 0;',
        'for (i = 0; i < sizeof(bb_voice); i++) ((uint8_t *)&bb_voice)[i] = 0;\n'
        '    for (i = 0; i < sizeof(bb47_extra_voice); i++) ((uint8_t *)&bb47_extra_voice)[i] = 0;\n'
        '    bb47_primary_key=0xFFu; bb47_second_key=0xFFu; bb47_poly_prev_notes=0u;',
        'recovery/reset extra voice cleanup')
    for marker in ('"BBOY STARTUP 947"', '"SEQ DESKTOP PARITY 947"',
                   '"FM1 FACTORY VOICES 8 946"', '"FM TWO VOICE KEYBED 947"'):
        if src.count(marker) != 1:
            raise SystemExit(f'STOP: Beta 4.7 missing/duplicate source marker {marker}')
    for banned in ('"BBOY STARTUP 946"', '"SEQ DESKTOP PARITY 946"',
                   'FM-1_946', 'FM-1_945'):
        if banned in src:
            raise SystemExit(f'STOP: Beta 4.7 stale identity in generated C: {banned}')
    return src


orig_materialise = b46.materialise_beta46


def materialise_beta47():
    hashes = orig_materialise()  # All inherited 4.6/4.5/4.4 gates run first.
    path = base.GEN / 'bboy_beta43.c'
    before = path.read_text()
    after = patch_poly_source(before)
    drums = base.DRUM['read_bank']()
    base.validate_beta44_retained_payloads(before, after, drums)
    # The new build changes only the FM voice allocation/audio path, not the
    # original factory VCED, drum payloads, A/B/C samples or transport code.
    for voice in ("BB46_FACTORY_VCED", "BB47_POLY_MARKER"):
        if voice not in after:
            raise SystemExit(f"STOP: Beta 4.7 required source structure missing: {voice}")
    path.write_text(after)
    hashes['bboy_beta43.c'] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


base.SEED['materialise_beta43'] = materialise_beta47


def promote_exact_link_guard():
    """Retarget solely the inherited 946 application ID, never skip checks."""
    original = base.SEED['build_app']
    code = original.__code__
    old, new = b'FM-1_946', b'FM-1_947'
    constants = list(code.co_consts)
    loc = []
    for i, c in enumerate(constants):
        if type(c) is bytes and c == old:
            loc.append((i, None))
        elif type(c) is tuple:
            loc += [(i,j) for j,v in enumerate(c) if type(v) is bytes and v == old]
    if len(loc) != 1 or 'required_markers' not in code.co_varnames:
        raise SystemExit('STOP: expected exactly one inherited 946 linked identity guard')
    i,j = loc[0]
    if j is None:
        constants[i] = new
    else:
        t = list(constants[i]); t[j] = new; constants[i] = tuple(t)
    promoted = code.replace(co_consts=tuple(constants))
    if (promoted.co_code != code.co_code or promoted.co_varnames != code.co_varnames or
        promoted.co_names != code.co_names):
        raise SystemExit('STOP: unexpected change to inherited validation logic')
    fn = FunctionType(promoted, original.__globals__, original.__name__, original.__defaults__, original.__closure__)
    fn.__kwdefaults__ = original.__kwdefaults__
    base.SEED['build_app'] = fn

promote_exact_link_guard()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument('--stock', type=Path, required=True)
    args = p.parse_args()
    stock = args.stock.expanduser().resolve()
    raw = stock.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base.base.STOCK_SHA256:
        raise SystemExit('STOP: original V15 stock firmware checksum mismatch')
    b46.factory.validated_voices()
    if base.base.use_docker():
        ck = subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if ck.returncode:
            raise SystemExit('STOP: Docker Desktop not running')
    app, build = base.SEED['build_app']()
    src = (base.GEN/'bboy_beta43.c').read_text()
    base.DXBANK['validate_bank_source'](src)
    drums = base.DRUM['read_bank']()
    base.B432_FINAL_DRUM(src, drums)
    bank = base.SOURCE_BANK()
    b46.b45.validate_beta45_source_bank(src.replace('"BBOY STARTUP 947"','"BBOY STARTUP 945"'), bank)
    frozen = src.replace('"BBOY STARTUP 947"','"BBOY STARTUP 940"').replace(
        '"SEQ DESKTOP PARITY 947"','"SEQ DESKTOP PARITY 940"').replace('FM-1_947','FM-1_940')
    base.validate_beta44_source(frozen)
    # No stripping of inherited bank or safety checks. Full linked comparison.
    for marker in (b'FM-1_947',b'BBOY STARTUP 947',b'SEQ DESKTOP PARITY 947',
                   b'FM1 FACTORY VOICES 8 946', b'FM TWO VOICE KEYBED 947',
                   b'FM HELD NOTE CAPTURE 945', b'96 PPQN TRANSPORT', b'CLICK COUNTIN UNDO'):
        if marker not in app:
            raise SystemExit(f'STOP: missing linked Beta 4.7 marker {marker!r}')
    for voice in (b'PITCH TEST',b'FM STACK  ',b'FEEDBACK  ',b'FIXED316  ',b'MULTI ALG5'):
        if app.count(voice) != 1:
            raise SystemExit(f'STOP: inherited diagnostic bank missing/duplicated {voice!r}')
    for i, vc in enumerate(b46.factory.validated_voices()):
        if app.count(vc) != 1:
            raise SystemExit(f'STOP: factory VCED {i} missing/duplicated after link')
    for item in bank:
        if app.count(item['encoded']) != 1:
            raise SystemExit(f'STOP: source {item["letter"]} data lost/duplicated')
    for bad in (b'FM-1_940',b'FM-1_945',b'FM-1_946',b'BBOY STARTUP 946',b'usb_update_mode'):
        if bad in app:
            raise SystemExit(f'STOP: forbidden stale/unsafe linked marker {bad!r}')
    free = base.base.STOCK_APP_SLOT - len(app)
    if free < MIN_FREE_APP:
        raise SystemExit(f'STOP: app size too large, free tail={free} bytes')
    symbols = base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for name in ('bb47_poly_keys','bb47_poly_all_off','bb_fm_note_on','bb_msfa_voice_compute',
                 'bb440_dispatch_tick','bb440_click_mix_one','bb430_seq_service'):
        if not re.search(r'\b'+re.escape(name)+r'$',symbols,re.M):
            raise SystemExit(f'STOP: expected Beta 4.7 linked symbol {name!r} missing')
    pkg, meta = base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out = base.BUILD/'FM1_BBoy_Hardware_Beta47.fwsc';out.write_bytes(pkg)
    pf = base.HW/'tools'/'preflight.py'
    run = subprocess.run([sys.executable,str(pf),str(out)],cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta47_Preflight.txt').write_text(run.stdout)
    print(run.stdout)
    if run.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: original recovery package preflight failed')
    report = [
        'FM-1 B-BOY BETA 4.7 — TWO VOICE KEYBED PILOT','='*49,'',
        f'Candidate: {out}', f'Identity: {PRODUCT}',
        f'Package SHA256: {meta["package_sha256"]}', f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {meta["app_bytes"]} / {meta["app_slot"]}',f'Free app tail: {free}',
        f'RAM data+bss: {build["ram_data_bss"]} / 98304',
        f'RAM flash code: {build["ram_text"]} / 24576',
        f'Entry point: 0x{build["entry"]:08X}',
        f'Stock SHA256: {meta["stock_sha256"]}',
        f'SLOOP HAL pin: {build["sloop_commit"]}', '',
        'PASS: original factory bank, engineering reference bank, 4.6/4.5 sequencer and sample/drum gates',
        'NEW: two MSFA FM voices on SYNTH keyboard ONLY when transport stopped',
        'NEW: serial block synthesis (no new operator algorithms), 64-bit voice summation',
        'NEW: key-up per voice and defensive no-steal handling; third key ignored until re-pressed',
        'UNCHANGED: FM sequencer still MONOPHONIC and held note recording preserved',
        'UNCHANGED: factory voice VCED data and selection; still no full pitch EG/LFO',
        'LIMIT: transport running uses proven mono keyboard path',
        'TEST: single note parity; hold 2 adjacent keys; release each separately',
        'TEST: play long pad release tails; then tap third note (ignored if 2 active)',
        'TEST: start transport and check click/drums/sampler/SEQ timing for underruns',
        'DO NOT FLASH BEFORE INDEPENDENT PACKAGE/REPORT REVIEW',
    ]
    (base.BUILD/'Beta47_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print('Beta 4.7 candidate:',out)
    print('Upload firmware, build report, and preflight before flashing.')
    return 0

if __name__=='__main__':
    raise SystemExit(main())
