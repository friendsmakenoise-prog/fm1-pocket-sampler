#!/usr/bin/env python3
"""FM-1 B-Boy Beta 5.6: four-note USER and factory chord PERFORMANCE (FIX1).

Builds on the hardware-verified four-voice Beta 5.5 FIX4. The FM engine,
voice allocator, mixer, DSP, 128-presets, drums and existing two-note sequencer
are unchanged. Only live chord mapping, capture limit and panel wording change.
The original Beta55 safety/stock provenance chain runs before this overlay.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import FunctionType

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P55 = HERE / 'build_beta55.py'
if not P55.is_file():
    raise SystemExit('STOP: validated hardware Beta55 FIX4 source required')
spec = importlib.util.spec_from_file_location('bboy_beta55_hardware_baseline', P55)
b55 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b55)
base = b55.base
b54 = b55.b54
b53 = b55.b53
PRODUCT = 'FM-1_960'
MIN_FREE_APP = b55.MIN_FREE_APP
MAX_RAM_DATA = b55.MAX_RAM_DATA
MAX_RAM_FAST = b55.MAX_RAM_FAST

# The old helper is deliberately retained for the original 2-note recording
# lane. Only the live CHORD performance mapper calls this four-note helper.
FOUR_LOWEST = r'''/* B-Boy 5.6: live-only four-note chord selection. SEQ recording stays POLY2. */
static const char BB56_CHORD_MARKER[] __attribute__((used))="FM USER CHORD FOUR 960";
static uint32_t bb56_four_lowest(uint32_t mask)
{
    uint32_t k,count=0u,result=0u;
    for(k=0u;k<BB49_NOTES;k++)if(mask&(1u<<k)){
        result|=1u<<k;if(++count==4u)break;
    }
    return result;
}
'''

MARKER_PROMOTION = (
    ('"BBOY STARTUP 959"', '"BBOY STARTUP 960"'),
    ('"SEQ DESKTOP PARITY 959"', '"SEQ DESKTOP PARITY 960"'),
    ('"FM PERFORMANCE CHORD ARP 959"', '"FM PERFORMANCE CHORD ARP 960"'),
    ('"FM VOICE PRIORITY CLEAR 959"', '"FM VOICE PRIORITY CLEAR 960"'),
    ('"FM FOUR VOICE SAFE DSP 959"', '"FM FOUR VOICE SAFE DSP 960"'),
)


def replace_one(src: str, old: str, new: str, label: str) -> str:
    found = src.count(old)
    if found != 1:
        raise SystemExit(f'STOP: Beta56 {label}: source anchor count {found}, expected 1')
    return src.replace(old, new, 1)


def definition_bounds(src: str, signature: str) -> tuple[int, int]:
    """Locate exactly one C *definition*, ignoring same-signature prototypes.

    The inherited 4.9 source declares bb49_perf_map before bb48_drive and
    implements it later; counting signature text alone incorrectly finds two.
    Scan all occurrences and accept one whose next nonspace token is '{'.
    No source validation is disabled or relaxed.
    """
    definitions = []
    cursor = 0
    while True:
        start = src.find(signature, cursor)
        if start < 0:
            break
        cursor = start + len(signature)
        op = cursor
        while op < len(src) and src[op].isspace():
            op += 1
        if op < len(src) and src[op] == '{':
            definitions.append((start, base._find_matching_brace(src, op) + 1))
        elif op >= len(src) or src[op] != ';':
            raise SystemExit('STOP: Beta56 unexpected C signature context ' + signature)
    if len(definitions) != 1:
        raise SystemExit(f'STOP: Beta56 actual C definitions {len(definitions)} != 1: {signature}')
    return definitions[0]


def edit_c_function(src: str, signature: str, old: str, new: str, label: str) -> str:
    start, end = definition_bounds(src, signature)
    return src[:start] + replace_one(src[start:end], old, new, label) + src[end:]


def live_chord_overlay(src: str) -> str:
    """Promote only live CHORD to 4; preserve 2-note recording unchanged."""
    sig = 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)'
    # Insert immediately before the implementation, NOT the early prototype.
    # Both contain the same signature, so replace_one() is wrong here.
    begin, _ = definition_bounds(src, sig)
    src = src[:begin] + FOUR_LOWEST + '\n' + src[begin:]
    src = edit_c_function(src, sig,
        'if(bb49_mode==2u)return bb49_two_lowest(bb49_chord_pool(physical));',
        'if(bb49_mode==2u)return bb56_four_lowest(bb49_chord_pool(physical));',
        'live USER/MAJ7/other CHORD dispatch')
    # Capture exactly what four independent envelopes can reproduce. Existing
    # six-entry array is untouched; the capture count is now restricted to 4.
    src = edit_c_function(src, 'static void bb49_capture_chord(uint32_t physical)',
        'if(count<6u)bb49_user_intervals[count++]=(int8_t)(i-root);',
        'if(count<4u)bb49_user_intervals[count++]=(int8_t)(i-root);',
        'USER chord capture capacity')
    # Critical: leave bb49_chord_record_route() and its bb49_two_lowest()
    # untouched. The on-device sequencer stores only two notes per step.
    src = edit_c_function(src, 'static void bb49_render_perf(uint16_t *px,uint32_t sy)',
        '"HOLD 2 KEYS + SEL USER"',
        '"HOLD 2-4 KEYS + SEL USER"',
        'chord capture legend')
    src = edit_c_function(src, 'static void bb49_render_perf(uint16_t *px,uint32_t sy)',
        '"ARP CLOSE - 2 VOICE LIMIT"',
        '"CHORD 4 VOICE / SEQ REC 2"',
        'live/recording limits legend')
    return src


def patch_source(src: str) -> str:
    # Let the hardware-proven FIX4 validator scrutinise the source BEFORE
    # changing it. All inherited stock/bank/voice validators already ran.
    b55.validate_source(src)
    if 'FM USER CHORD FOUR 960' in src:
        raise SystemExit('STOP: Beta56 already installed into C source')
    old_render = _c_function(src, 'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)')
    old_allocator = _c_function(src, 'static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)')
    old_record = _c_function(src, 'static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)')
    src = live_chord_overlay(src)
    for old, new in MARKER_PROMOTION:
        src = replace_one(src, old, new, 'version marker promotion')
    n = src.count('FM-1_959')
    if n < 1 or 'FM-1_960' in src:
        raise SystemExit('STOP: Beta56 stale/incorrect identity before promotion')
    src = src.replace('FM-1_959', 'FM-1_960')
    if src.count('FM-1_960') != n:
        raise SystemExit('STOP: Beta56 identity promotion failed')
    validate_source(src)
    if _c_function(src, 'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)') != old_render:
        raise SystemExit('STOP: Beta56 modified previously tested FM audio renderer')
    if _c_function(src, 'static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)') != old_allocator:
        raise SystemExit('STOP: Beta56 modified previously tested voice allocation')
    if _c_function(src, 'static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)') != old_record:
        raise SystemExit('STOP: Beta56 modified existing two-note record lane')
    return src


def _c_function(src: str, sig: str) -> str:
    start, end = definition_bounds(src, sig)
    return src[start:end]


def validate_source(src: str) -> None:
    required = (
        '"BBOY STARTUP 960"', '"SEQ DESKTOP PARITY 960"',
        '"FM PERFORMANCE CHORD ARP 960"', '"FM VOICE PRIORITY CLEAR 960"',
        '"FM FOUR VOICE SAFE DSP 960"', '"FM USER CHORD FOUR 960"',
        '"FM FACTORY 128 VOICES 958"', '"BB01 SIXTEEN DRUMS 956"',
        '"MIXER REAL FIVE BUS 956"', '#define BB55_POLY_VOICES 4u',
        'if(bb49_mode==2u)return bb56_four_lowest(bb49_chord_pool(physical));',
        'if(count<4u)bb49_user_intervals[count++]=(int8_t)(i-root);',
        '"HOLD 2-4 KEYS + SEL USER"', '"CHORD 4 VOICE / SEQ REC 2"',
        'bb53_gain_i32((int32_t)sum,3u)', 's=bb_sample_mix_one(s);',
        's=bb440_click_mix_one(s);', 's=bb_chop_mix_one(s);',
        's=bb40_preview_mix_one(s);', 's=bb_clip24(s);',
    )
    for tag in required:
        if src.count(tag) != 1:
            raise SystemExit(f'STOP: Beta56 live source gate {tag}: count {src.count(tag)}')
    for old, new in MARKER_PROMOTION:
        if src.count(old) or src.count(new) != 1:
            raise SystemExit('STOP: Beta56 source feature promotion incomplete')
    if src.count('FM-1_960') < 1 or 'FM-1_959' in src:
        raise SystemExit('STOP: Beta56 product identity incorrect')
    live = _c_function(src, 'static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)')
    capture = _c_function(src, 'static void bb49_capture_chord(uint32_t physical)')
    record = _c_function(src, 'static void bb49_chord_record_route(uint32_t physical,uint32_t allow_step)')
    helper = _c_function(src, 'static uint32_t bb56_four_lowest(uint32_t mask)')
    if live.count('bb56_four_lowest(bb49_chord_pool(physical))') != 1:
        raise SystemExit('STOP: Beta56 live chord mapper not connected')
    if 'bb49_two_lowest(bb49_chord_pool(physical))' not in record:
        raise SystemExit('STOP: Beta56 recording lane no longer two notes')
    if 'if(++count==4u)break;' not in helper or 'if(count<4u)' not in capture:
        raise SystemExit('STOP: Beta56 four-voice chord bounds lost')
    if 'if(bb49_mode==3u)' not in live or 'if(bb49_mode==0u)return physical;' not in live:
        raise SystemExit('STOP: Beta56 ARP/POLY routing changed')
    render = _c_function(src, 'static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)')
    audio_path = ('bb53_gain_i32((int32_t)sum,3u)', 's=bb_sample_mix_one(s);',
                  's=bb440_click_mix_one(s);', 's=bb_chop_mix_one(s);',
                  's=bb40_preview_mix_one(s);',
                  's=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
                  's=bb_clip24(s);')
    if any(render.count(s) != 1 for s in audio_path) or \
       list(map(render.index, audio_path)) != sorted(map(render.index, audio_path)):
        raise SystemExit('STOP: Beta56 inherited full five-bus audio path changed')


_previous_materialise = base.SEED['materialise_beta43']
def materialise_beta56():
    hashes = _previous_materialise()  # Complete old Beta55 safety checks first.
    path = base.GEN / 'bboy_beta43.c'
    src = patch_source(path.read_text())
    path.write_text(src)
    hashes['bboy_beta43.c'] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43'] = materialise_beta56


# The inherited linker still requires its genuine ELF symbols; change only
# the ONE expected binary identity constant, exactly as Beta55 did.
_original = base.SEED['build_app']
code = _original.__code__
constants = list(code.co_consts)
hits = []
for i, value in enumerate(constants):
    if type(value) is bytes and value == b'FM-1_959':
        hits.append((i, None))
    elif type(value) is tuple:
        hits.extend((i, j) for j, v in enumerate(value)
                    if type(v) is bytes and v == b'FM-1_959')
if len(hits) != 1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta56 inherited linked identity gate changed')
i, j = hits[0]
if j is None:
    constants[i] = b'FM-1_960'
else:
    values = list(constants[i])
    values[j] = b'FM-1_960'
    constants[i] = tuple(values)
patched_code = code.replace(co_consts=tuple(constants))
if patched_code.co_code != code.co_code or patched_code.co_names != code.co_names or patched_code.co_varnames != code.co_varnames:
    raise SystemExit('STOP: Beta56 altered inherited linker instructions')
new_fn = FunctionType(patched_code, _original.__globals__, _original.__name__, _original.__defaults__, _original.__closure__)
new_fn.__kwdefaults__ = _original.__kwdefaults__
base.SEED['build_app'] = new_fn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--stock', required=True, type=Path)
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    raw = stock.read_bytes()
    if hashlib.sha256(raw).hexdigest() != base.base.STOCK_SHA256:
        raise SystemExit('STOP: official pinned V15 stock firmware hash mismatch')
    if base.base.use_docker() and subprocess.run(['docker', 'info'], capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross toolchain unavailable')
    app, meta = base.SEED['build_app']()
    src = (base.GEN / 'bboy_beta43.c').read_text()
    core = (base.GEN / 'bboy_msfa_core.c').read_text()
    validate_source(src)
    for token in ('bb55_sat_add', '(int64_t)y0+(int64_t)y', '(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:
            raise SystemExit('STOP: missing Beta55 inherited overflow guard '+token)
    if b54._verified54 is None or app.count(b54._verified54) != 1:
        raise SystemExit('STOP: linked 128 factory preset payload changed/missing')
    if len(b53._encoded53) != 16:
        raise SystemExit('STOP: linked 16-voice drum bank was not encoded')
    for hit in b53._encoded53:
        if app.count(hit['coded']) != 1:
            raise SystemExit('STOP: linked drum sample changed '+hit['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded']) != 1:
            raise SystemExit('STOP: original sampler source changed '+sample['letter'])
    for voice in b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice) != 1:
            raise SystemExit('STOP: inherited factory diagnostic voice changed')
    tags = (
        b'BBOY STARTUP 960', b'SEQ DESKTOP PARITY 960',
        b'FM PERFORMANCE CHORD ARP 960', b'FM VOICE PRIORITY CLEAR 960',
        b'FM FOUR VOICE SAFE DSP 960', b'FM USER CHORD FOUR 960',
        b'FM FACTORY 128 VOICES 958', b'FM MONO SEQ RULES 957',
        b'BB01 SIXTEEN DRUMS 956', b'MIXER REAL FIVE BUS 956',
    )
    for tag in tags:
        if app.count(tag) != 1:
            raise SystemExit('STOP: linked Beta56 feature marker missing/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_960', b'IDENTITY FM-1_960'):
        if app.count(tag) != 1:
            raise SystemExit('STOP: linked Beta56 product identity wrong '+repr(tag))
    if app.count(b'FM-1_960') != 2 or b'FM-1_959' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: linked firmware has stale/unsafe ROM identity')
    free = base.base.STOCK_APP_SLOT - len(app)
    if free < MIN_FREE_APP:
        raise SystemExit(f'STOP: Beta56 flash reserve low: {free} bytes')
    if meta['ram_data_bss'] > MAX_RAM_DATA or meta['ram_text'] > MAX_RAM_FAST:
        raise SystemExit('STOP: Beta56 RAM resource budget exceeded')
    pkg, info = base.base.patch_stock_fwsc(raw, app, PRODUCT)
    out = base.BUILD / 'FM1_BBoy_Hardware_Beta56.fwsc'
    out.write_bytes(pkg)
    pre = subprocess.run([sys.executable, str(base.HW / 'tools' / 'preflight.py'), str(out)],
                         capture_output=True, text=True, cwd=ROOT)
    (base.BUILD / 'Beta56_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta56 protected boot/storage preflight rejected')
    report = [
        'B-BOY BETA 5.6 -- FOUR-NOTE LIVE USER CHORD', '='*60, '',
        f'Candidate: {out}', f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}', f'Package bytes: {len(pkg)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}', f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}', f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'LIVE CHORD: 2-4 captured keys play simultaneously on four FM voices',
        'LIVE CHORD: standard MAJ7/MIN7/7 and USER shapes may use all four voices',
        'USER CAPTURE: max 4 notes; existing SEL capture and 27-key range retained',
        'SEQUENCER: remains exactly two simultaneous note slots per FM step',
        'DSP: proven Beta55 FIX4 4-voice renderer, full A/B/C/DR/CLICK routing unchanged',
        'PRESERVED: 128 factory presets, 16 drums, 16 lanes, stock boot/recovery',
        'SIX VOICES: not attempted; requires dedicated CPU headroom/budget tests',
        'CANDIDATE: independent review required BEFORE flashing',
    ]
    (base.BUILD / 'Beta56_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout)
    print('Candidate:', out)
    print('Upload FWSC + Beta56_Build_Report.txt + Beta56_Preflight.txt BEFORE flashing.')


if __name__ == '__main__':
    main()
