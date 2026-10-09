#!/usr/bin/env python3
"""Beta 5.1: lossily encode ONLY the eight original drum PCM16 arrays as 8-bit G.711 u-law.

All Beta 5.0 generation, provenance and retained-data validation runs FIRST on the
unchanged PCM reference. Post-generation transformation is the sole functional edit.
The A/B/C bank and factory voices are never rewritten.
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
B50 = HERE / 'build_beta50.py'
if not B50.is_file():
    raise SystemExit('STOP: require proven Beta50 source overlay before Beta51')
spec = importlib.util.spec_from_file_location('bboy_beta50_proven', B50)
b50 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b50)
base = b50.base
b47 = b50.b47
PRODUCT = 'FM-1_953'
MIN_FREE_APP = 8192
if len(PRODUCT) != 8: raise SystemExit('STOP: eight-character uploader ID required')


def once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f'STOP: Beta51 {why}: expected one source anchor, found {n}')
    return src.replace(old, new, 1)


def linear_to_ulaw(sample: int) -> int:
    """Bit-for-bit identical to Beta 4.2's 16-bit G.711 encoder and preview tool."""
    x = int(sample)
    sign = 0x80 if x < 0 else 0
    if x < 0: x = -x
    if x > 32635: x = 32635
    x += 0x84
    exponent, mask = 7, 0x4000
    while exponent > 0 and not (x & mask):
        exponent -= 1
        mask >>= 1
    mantissa = (x >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa)) & 0xFF


def format_u8(samples: bytes, width: int = 32) -> str:
    return '\n'.join('    '+','.join(str(x) for x in samples[i:i+width])+','
                     for i in range(0, len(samples), width))


def get_original_drums():
    # Beta 3.8 read_bank checks the EXACT eight original WAV SHA-1 Git blobs,
    # lengths, 44.1 kHz sample rate and PCM16 sample format before downmix.
    drums = base.DRUM['read_bank']()
    if len(drums) != 8:
        raise SystemExit('STOP: original eight-drum bank incomplete')
    if [x['label'] for x in drums] != ['RIM','SHAKER','CONGA','OHH','CHH','CLAP','SNARE','KICK']:
        raise SystemExit('STOP: drum physical-pad order changed')
    return drums


def convert_drums(src: str, drums: list[dict]) -> tuple[str, dict[str, bytes]]:
    """Single final-stage payload + two-read substitution; fail closed on any drift."""
    if src.count('"BBOY STARTUP 952"') != 1 or src.count('"FM VOICE PRIORITY CLEAR 952"') != 1:
        raise SystemExit('STOP: Beta51 input not the validated Beta50 source')
    if src.count('static const int16_t BB420_ULAW_DECODE[256]') != 1:
        raise SystemExit('STOP: existing sampler u-law decoder table missing/ambiguous')
    if src.count('static const int16_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]') != 1:
        raise SystemExit('STOP: inherited PCM16 drum pointer layout changed')

    encodings: dict[str, bytes] = {}
    for drum in drums:
        label, frames, pcm = drum['label'], drum['frames'], drum['samples']
        if len(pcm) != frames or frames < 64:
            raise SystemExit(f'STOP: invalid original PCM16 frames for {label}')
        symbol = base.DRUM['c_symbol'](label)
        signature = f'static const int16_t {symbol}[{frames}] = {{\n'
        # Locate the exact generated PCM array and its original static assert;
        # never blindly replace numeric literals that may occur elsewhere.
        if src.count(signature) != 1:
            raise SystemExit(f'STOP: missing/nonunique original PCM array {symbol}')
        p = src.index(signature)
        end = src.find('\n};', p+len(signature))
        if end == -1: raise SystemExit(f'STOP: unterminated PCM array {symbol}')
        old = src[p:end+3]
        actual = [int(x) for x in re.findall(r'-?\d+', old[len(signature):-3])]
        if actual != pcm:
            raise SystemExit(f'STOP: original PCM array mismatch {symbol}')
        encoded = bytes(linear_to_ulaw(v) for v in pcm)
        if len(encoded) != frames:
            raise SystemExit(f'STOP: output u-law length mismatch {symbol}')
        new = f'static const uint8_t {symbol}[{frames}] = {{\n'+format_u8(encoded)+'\n};'
        src = src[:p]+new+src[end+3:]
        encodings[label] = encoded

    # Preserves one physical drum voice per pad, the existing Q16.16 tuning,
    # interpolation, length/end-of-sample and retrigger fades, and the mixer.
    src = once(src,
        'static const int16_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]',
        'static const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]',
        '8-bit drum pointer table')

    # The drum mixer is defined before the 4.2 sampler decoder table in some
    # historical generated layouts. A C11 forward declaration makes the EXACT
    # same 256-entry table available with zero duplication or runtime init.
    signature = 'static int32_t bb_sample_mix_one(int32_t synth)'
    src = once(src, signature,
               'static const int16_t BB420_ULAW_DECODE[256];\n'+signature,
               'forward declaration of shared u-law table')
    pos = src.index(signature)
    opened = src.index('{',pos)
    ended = base._find_matching_brace(src,opened)+1
    mixer = src[pos:ended]
    mixer = once(mixer,'const int16_t *data;', 'const uint8_t *data;', 'drum mixer data type')
    mixer = once(mixer,'s0 = (int32_t)data[idx];',
                 's0 = (int32_t)BB420_ULAW_DECODE[data[idx]];', 'decoded left interpolant')
    mixer = once(mixer,'s1 = (int32_t)data[idx + 1u];',
                 's1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];', 'decoded right interpolant')
    src = src[:pos]+mixer+src[ended:]

    # Legacy 3.8 marker strings MUST remain; older linked validators require
    # them for source provenance. This NEW marker is the factual format tag.
    src = once(src,'static const int16_t BB420_ULAW_DECODE[256];\n',
        'static const char BB51_DRUM_FORMAT_MARKER[] __attribute__((used)) = "DRUM ULAW8 953";\n'
        'static const int16_t BB420_ULAW_DECODE[256];\n', 'new 5.1 format marker')

    for old,new in (
      ('"BBOY STARTUP 952"','"BBOY STARTUP 953"'),
      ('"SEQ DESKTOP PARITY 952"','"SEQ DESKTOP PARITY 953"'),
      ('"FM PERFORMANCE CHORD ARP 952"','"FM PERFORMANCE CHORD ARP 953"'),
      ('"FM VOICE PRIORITY CLEAR 952"','"FM VOICE PRIORITY CLEAR 953"'),
    ):
        src = once(src,old,new,'5.1 identity '+old)
    # The *linked app* has exactly two IDs, but the GENERATED C source does
    # not promise exactly two textual occurrences (unlinked definitions and
    # build-time references may also contain the ID).  Beta 5.0 / 4.9 have
    # already demonstrated this distinction.  Require that the source is
    # the expected 5.0 identity, promote every occurrence, and verify the
    # EXACT two linked contexts later in main() after compiling the app.
    source_id_count = src.count('FM-1_952')
    if source_id_count < 1:
        raise SystemExit('STOP: expected 5.0 FM-1_952 source identity missing')
    if 'FM-1_953' in src:
        raise SystemExit('STOP: unexpected premature 5.1 identity in 5.0 baseline')
    src = src.replace('FM-1_952','FM-1_953')
    if 'FM-1_952' in src or src.count('FM-1_953') != source_id_count:
        raise SystemExit('STOP: 5.1 source identity promotion incomplete')
    validate_source(src,drums,encodings)
    return src,encodings


def validate_source(src: str, drums: list[dict], encoded: dict[str,bytes]):
    for marker in ('"BBOY STARTUP 953"', '"SEQ DESKTOP PARITY 953"',
                   '"FM PERFORMANCE CHORD ARP 953"',
                   '"FM VOICE PRIORITY CLEAR 953"', '"DRUM ULAW8 953"'):
        if src.count(marker) != 1:
            raise SystemExit('STOP: missing/nonunique compiled-source marker '+marker)
    for label,data in encoded.items():
        symbol=base.DRUM['c_symbol'](label)
        start=f'static const uint8_t {symbol}[{len(data)}] = {{\n'
        if src.count(start)!=1:raise SystemExit('STOP: encoded drum array missing '+symbol)
        p=src.index(start)+len(start)
        q=src.index('\n};',p)
        numbers=bytes(int(v) for v in re.findall(r'\d+',src[p:q]))
        if numbers != data:raise SystemExit('STOP: encoded drum array corruption '+symbol)
        if f'static const int16_t {symbol}[' in src:
            raise SystemExit('STOP: old embedded PCM drum still linked '+symbol)
    if src.count('s0 = (int32_t)BB420_ULAW_DECODE[data[idx]];')!=1 or \
       src.count('s1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];')!=1:
        raise SystemExit('STOP: decoded drum reads not both present')
    if src.count('static const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]')!=1:
        raise SystemExit('STOP: 8-bit drum data pointers not retained')
    if src.count('BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]')!=1 or \
       src.count('BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES]')!=1 or \
       src.count('BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]')!=1:
        raise SystemExit('STOP: sampler bank layout unexpectedly changed')
    for preserved in ('bb_sample_trigger(uint32_t pad)',
                      'bb_sample_tune_steps(int32_t steps)',
                      'BB_SAMPLE_RETRIGGER_FADE','BB_SAMPLE_TUNE_STEP_Q16',
                      'bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask)',
                      'bb49_process_tick(tick);', 'bb49_print_capture_undo();',
                      'bb440_capture_undo(t);bb440_clear_track(t);'):
        if preserved not in src:raise SystemExit('STOP: retained 5.0 route missing '+preserved)

# Arrange to call every existing 5.0 materialiser and validator BEFORE editing
# source. Thus no inherited safety gates are weakened or side-stepped.
_old_materialise51 = base.SEED['materialise_beta43']
_encodings51 = {}
_drums51 = []
def materialise_beta51():
    hashes=_old_materialise51()                 # complete proven 5.0 source checks
    drums=get_original_drums()                  # original checksum-locked WAVs
    path=base.GEN/'bboy_beta43.c'
    original=path.read_text()
    updated,enc=convert_drums(original,drums)
    path.write_text(updated)
    _encodings51.clear();_encodings51.update(enc)
    _drums51.clear();_drums51.extend(drums)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes

base.SEED['materialise_beta43']=materialise_beta51

# Exact single 952 -> 953 app-marker update in inherited linker validation;
# retain identical compiled instructions, variable names and all other checks.
_original_build51=base.SEED['build_app']
_code51=_original_build51.__code__
_constants51=list(_code51.co_consts)
_positions51=[]
for i,c in enumerate(_constants51):
    if type(c) is bytes and c==b'FM-1_952':_positions51.append((i,None))
    elif type(c) is tuple:
        _positions51.extend((i,j) for j,v in enumerate(c) if type(v) is bytes and v==b'FM-1_952')
if len(_positions51)!=1 or 'required_markers' not in _code51.co_varnames:
    raise SystemExit('STOP: 5.1 inherited 5.0 binary-marker guard mismatch')
_i,_j=_positions51[0]
if _j is None:_constants51[_i]=b'FM-1_953'
else:
    values=list(_constants51[_i]);values[_j]=b'FM-1_953';_constants51[_i]=tuple(values)
_modified51=_code51.replace(co_consts=tuple(_constants51))
if (_modified51.co_code!=_code51.co_code or
    _modified51.co_names!=_code51.co_names or
    _modified51.co_varnames!=_code51.co_varnames):
    raise SystemExit('STOP: 5.1 linker guard altered inherited program')
_new_build51=FunctionType(_modified51,_original_build51.__globals__,
                          _original_build51.__name__,_original_build51.__defaults__,
                          _original_build51.__closure__)
_new_build51.__kwdefaults__=_original_build51.__kwdefaults__
base.SEED['build_app']=_new_build51


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--stock',type=Path,required=True)
    args=parser.parse_args()
    raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 firmware hash mismatch')
    b47.b46.factory.validated_voices()
    if base.base.use_docker():
        cp=subprocess.run(['docker','info'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if cp.returncode:raise SystemExit('STOP: Docker Desktop unavailable')
    app,build=base.SEED['build_app']()
    source=(base.GEN/'bboy_beta43.c').read_text()
    if not _drums51 or len(_encodings51)!=8:
        raise SystemExit('STOP: final 5.1 audio conversion was not executed')
    validate_source(source,_drums51,_encodings51)

    # Independently compare source A/B/C payloads to frozen generator values.
    bank=base.SOURCE_BANK()
    for item in bank:
        if app.count(item['encoded'])!=1:
            raise SystemExit('STOP: original sampler loop changed '+item['letter'])
    for voice in b47.b46.factory.validated_voices():
        if app.count(voice)!=1:
            raise SystemExit('STOP: original factory FM voice changed')
    for drum in _drums51:
        label=drum['label'];encoded=_encodings51[label]
        if app.count(encoded)!=1:
            raise SystemExit('STOP: exact encoded drum payload absent/duplicated '+label)
        # Original PCM16 is guaranteed by the full 5.0 chain BEFORE conversion.
        # Ensure no bulk PCM16 payload survived unchanged in linked app.
        if len(drum['pcm'])>=128 and app.find(drum['pcm'][:128])>=0:
            raise SystemExit('STOP: uncompressed drum payload survived '+label)
    for marker in (b'BBOY STARTUP 953',b'SEQ DESKTOP PARITY 953',
                   b'FM PERFORMANCE CHORD ARP 953',b'FM VOICE PRIORITY CLEAR 953',
                   b'DRUM ULAW8 953',b'FM TWO NOTE SEQ 949',b'FM RETRIGGER 9471',
                   b'FM1 FACTORY VOICES 8 946',b'96 PPQN TRANSPORT'):
        if app.count(marker)!=1:
            raise SystemExit('STOP: compiled 5.1 marker absent/duplicated '+repr(marker))
    for marker in (b'BETA 4.3.2 FM-1_953',b'IDENTITY FM-1_953'):
        if app.count(marker)!=1:
            raise SystemExit('STOP: compiled embedded product identity wrong '+repr(marker))
    if app.count(b'FM-1_953')!=2:
        raise SystemExit('STOP: compiled product marker should occur exactly twice')
    if any(marker in app for marker in (b'FM-1_952',b'FM-1_951',b'usb_update_mode')):
        raise SystemExit('STOP: stale product marker/unsafe ROM entry in app')

    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit(f'STOP: insufficient app reserve {free} / {MIN_FREE_APP}')
    if build['ram_data_bss']>98304 or build['ram_text']>24576:
        raise SystemExit('STOP: 5.1 RAM section over budget')
    sym=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    # bb_sample_mix_one is static and may be inlined into the real-time audio
    # path by -Os, leaving no *separate* ELF symbol. Check its actual source
    # invocation and both decoded interpolants instead of forcing noinline.
    if source.count('s = bb_sample_mix_one(s);') != 1:
        raise SystemExit('STOP: live audio render no longer calls drum mixer exactly once')
    if source.count('static int32_t bb_sample_mix_one(int32_t synth)') != 1:
        raise SystemExit('STOP: drum mixer implementation missing/nonunique')
    for read in ('s0 = (int32_t)BB420_ULAW_DECODE[data[idx]];',
                 's1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];'):
        if source.count(read) != 1:
            raise SystemExit('STOP: active mixer decoding lost '+read)
    # Keep strict linked presence for the intentionally preserved helpers.
    for name in ('bb_sample_trigger','bb48_drive','bb49_process_tick',
                 'bb50_priority_mask','bb430_seq_service'):
        if not re.search(r'\b'+re.escape(name)+r'$',sym,re.M):
            raise SystemExit('STOP: linked audio/sequence symbol missing '+name)

    package,meta=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta51.fwsc'
    out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta51_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: official stock boot/recovery preflight failed')
    original_bytes=sum(2*x['frames'] for x in _drums51)
    new_bytes=sum(len(_encodings51[x['label']]) for x in _drums51)
    report=[
        'FM-1 B-BOY BETA 5.1 — EIGHT DRUMS G.711 ULAW8',
        '='*51,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {meta["package_sha256"]}',f'Package bytes: {meta["package_bytes"]}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {build["ram_data_bss"]} / 98304',
        f'RAM flash code: {build["ram_text"]} / 24576',
        f'Entry point: 0x{build["entry"]:08X}',
        f'Stock SHA256: {meta["stock_sha256"]}',
        f'SLOOP HAL: {build["sloop_commit"]}','',
        f'Drum original PCM16 payload bytes: {original_bytes}',
        f'Drum encoded u-law payload bytes: {new_bytes}',
        f'Raw drum payload bytes recovered: {original_bytes-new_bytes}',
        f'Baseline Beta50 app bytes: 572792',
        f'Actual linked app difference from Beta50: {572792-len(app)}',
        'SOURCE VALIDATION: full inherited Beta 5.0 validation completed before conversion',
        'ENCODING: 8 original Git-hash-locked WAVs -> G.711 u-law8 at 44100 Hz',
        'DECODING: shared 256-entry Beta 4.2 sampler lookup table (no duplicate)',
        'PRESERVED: 8 voice slots, pad order, tune +/-12, timing, fades, retrigger, mix',
        'PRESERVED: A/B/C full sampler loops, FM voices, sequencer, chord/arp, controls',
        'NOTE: legacy PCM16 diagnostic marker retained for linked validator compatibility',
        'LIMIT: lossy sample encoding, hardware CPU stress/listening tests required',
        'DO NOT FLASH before independent firmware + preflight validation',
    ]
    (base.BUILD/'Beta51_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout)
    print('Beta51 candidate:',out)
    print('Upload firmware, Beta51_Build_Report.txt, Beta51_Preflight.txt before flashing')
    return 0

if __name__=='__main__':raise SystemExit(main())
