#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 4.2 — Three-Source Sampler Bank Alpha.

Beta 4.2 builds directly on the hardware-proven Beta 4.1 / FM-1_910
three-track sampler and replaces the shared Break 01 test source with three
distinct user-supplied 90-BPM loops:

  A  drums
  B  chopped guitar
  C  bass

The source WAVs are frozen by SHA256. To fit three complete 2-bar loops in the
stock app slot, each is downmixed/normalised, deterministically resampled to
14.4 kHz and stored as 8-bit G.711-style mu-law. The 76,800-byte payloads retain
random-access chop playback while the hardware-proven FM-1_903 strip UI and
FM-1_910 independent A/B/C voice architecture remain the base.
'''
from __future__ import annotations

import argparse
import hashlib
import re
import struct
import subprocess
import sys
import wave
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B41_PATH = TOOLS / "build_beta41.py"

PRODUCT = "FM-1_920"
SOURCE_RATE = 14400
SOURCE_FRAMES = 76800
SOURCE_BPM = 90
SOURCE_PEAK = 30000

SOURCE_SPECS = (
    ("A", "DRUMS",  ROOT / "assets/sampler/beta42/A_DRUMS.wav",
     "105f37e5b3f52a14a36b1a8e670e82a6d75b313813bbce4948de4fb961a59154", 2),
    ("B", "GUITAR", ROOT / "assets/sampler/beta42/B_GUITAR.wav",
     "41bc00ee1371cf7f9f0a080042af66db2475928578cddf4b3268ff4a8fa20a8a", 1),
    ("C", "BASS",   ROOT / "assets/sampler/beta42/C_BASS.wav",
     "8060c5e7f9f838ccc3a42841778e741d3b2c4eecf7b449e201c3d73dc972a5ba", 1),
)


def load_beta41_seed():
    if not B41_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta41.py is required")
    src = B41_PATH.read_text()
    for old, new in (
        ("BETA 4.1", "BETA 4.2"),
        ("Beta 4.1", "Beta 4.2"),
        ("Beta41", "Beta42"),
        ("beta41", "beta42"),
        ("FM-1_910", PRODUCT),
    ):
        src = src.replace(old, new)
    ns = {"__name__": "build_beta42_track_seed", "__file__": str(B41_PATH), "__package__": None}
    exec(compile(src, str(B41_PATH), "exec"), ns)
    needed = ("SEED", "DXBANK", "DRUM", "base", "BUILD", "GEN", "materialise_beta42")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 4.1 seed missing: " + ", ".join(missing))
    return ns


B41 = load_beta41_seed()
SEED = B41["SEED"]
DXBANK = B41["DXBANK"]
DRUM = B41["DRUM"]
base = B41["base"]
BUILD = B41["BUILD"]
GEN = B41["GEN"]
ORIG_MATERIALISE = B41["materialise_beta42"]


def tune_table_q16() -> list[int]:
    base_step = int(round(65536.0 * SOURCE_RATE / 44100.0))
    return [int(round(base_step * (2.0 ** (semi / 12.0)))) for semi in range(-36, 37)]




def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def linear_to_ulaw(sample: int) -> int:
    BIAS = 0x84
    CLIP = 32635
    x = int(sample)
    sign = 0x80 if x < 0 else 0
    if x < 0:
        x = -x
    if x > CLIP:
        x = CLIP
    x += BIAS
    exponent = 7
    mask = 0x4000
    while exponent > 0 and not (x & mask):
        exponent -= 1
        mask >>= 1
    mantissa = (x >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa)) & 0xFF


def ulaw_to_linear(code: int) -> int:
    BIAS = 0x84
    u = (~int(code)) & 0xFF
    sign = u & 0x80
    exponent = (u >> 4) & 7
    mantissa = u & 0x0F
    x = ((mantissa << 3) + BIAS) << exponent
    x -= BIAS
    return -x if sign else x


def decode_table() -> list[int]:
    return [ulaw_to_linear(i) for i in range(256)]


def read_source(spec) -> dict:
    letter, label, path, expected_sha, expected_channels = spec
    if not path.is_file():
        raise SystemExit(f"STOP: Beta 4.2 source missing: {path.relative_to(ROOT)}")
    raw = path.read_bytes()
    got_sha = sha256(raw)
    if got_sha != expected_sha:
        raise SystemExit(f"STOP: Beta 4.2 {letter} source SHA changed: {got_sha} != {expected_sha}")
    with wave.open(str(path), "rb") as w:
        channels = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        frames = w.getnframes()
        comp = w.getcomptype()
        pcm = w.readframes(frames)
    if channels != expected_channels or width != 2 or rate != 44100 or comp != "NONE":
        raise SystemExit(
            f"STOP: Beta 4.2 {letter} WAV format changed "
            f"(ch={channels}, width={width}, rate={rate}, comp={comp})"
        )
    if frames != 235200 or len(pcm) != frames * channels * 2:
        raise SystemExit(f"STOP: Beta 4.2 {letter} expected 235200 frames; found {frames}")
    vals = list(struct.unpack("<" + "h" * (frames * channels), pcm))
    if channels == 2:
        mono = [(vals[i] + vals[i + 1]) // 2 for i in range(0, len(vals), 2)]
    else:
        mono = vals
    peak = max(abs(v) for v in mono)
    if peak < 1000:
        raise SystemExit(f"STOP: Beta 4.2 {letter} source appears silent")
    mono = [max(-32768, min(32767, int((int(v) * SOURCE_PEAK) / peak))) for v in mono]

    # 44.1 -> 14.4 kHz deterministic integer linear interpolation.
    out = []
    for i in range(SOURCE_FRAMES):
        pos_num = i * 44100
        idx = pos_num // SOURCE_RATE
        frac = pos_num - idx * SOURCE_RATE
        if idx >= frames - 1:
            v = mono[-1]
        else:
            num = int(mono[idx]) * (SOURCE_RATE - frac) + int(mono[idx + 1]) * frac
            if num >= 0:
                v = (num + SOURCE_RATE // 2) // SOURCE_RATE
            else:
                v = -((-num + SOURCE_RATE // 2) // SOURCE_RATE)
        out.append(max(-32768, min(32767, int(v))))

    encoded = bytes(linear_to_ulaw(v) for v in out)
    pcm16 = struct.pack("<" + "h" * len(out), *out)
    if len(encoded) != SOURCE_FRAMES:
        raise SystemExit(f"STOP: Beta 4.2 {letter} encoded length mismatch")
    return {
        "letter": letter, "label": label, "path": path,
        "relpath": path.relative_to(ROOT).as_posix(), "raw_sha256": got_sha,
        "channels": channels, "source_frames": frames, "source_rate": rate,
        "target_frames": SOURCE_FRAMES, "target_rate": SOURCE_RATE,
        "resampled_pcm_sha256": sha256(pcm16), "encoded": encoded,
        "encoded_sha256": sha256(encoded), "peak_before_normalise": peak,
    }


def source_bank() -> list[dict]:
    out = [read_source(spec) for spec in SOURCE_SPECS]
    if len({x["encoded_sha256"] for x in out}) != 3:
        raise SystemExit("STOP: Beta 4.2 source payloads are not distinct")
    return out


def format_u8(raw: bytes, per_line: int = 32) -> str:
    return "\n".join(
        "    " + ",".join(str(v) for v in raw[i:i + per_line]) + ","
        for i in range(0, len(raw), per_line)
    )


def format_i16(values: list[int], per_line: int = 16) -> str:
    return "\n".join(
        "    " + ",".join(str(v) for v in values[i:i + per_line]) + ","
        for i in range(0, len(values), per_line)
    )


def equal_bounds() -> list[int]:
    return [(SOURCE_FRAMES * i) // 24 for i in range(25)]


def source_c(bank: list[dict]) -> str:
    a, b, c = bank
    return f'''static const char BB420_BANK_MARKER[] __attribute__((used)) = "ABC DISTINCT SOURCE BANK";
static const char BB420_FORMAT_MARKER[] __attribute__((used)) = "14400 ULAW8 MONO";
static const char BB420_FULL_MARKER[] __attribute__((used)) = "THREE FULL 90BPM LOOPS";
static const char BB420_A_MARKER[] __attribute__((used)) = "A DRUM SF_BEATC90_07";
static const char BB420_B_MARKER[] __attribute__((used)) = "B GTR SF_CHOPGTR90C_03";
static const char BB420_C_MARKER[] __attribute__((used)) = "C BASS SF_MRONBASS90C_02";

static const int16_t BB420_ULAW_DECODE[256] = {{
{format_i16(decode_table())}
}};

static const uint8_t BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES] = {{
{format_u8(a["encoded"])}
}};
static const uint8_t BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES] = {{
{format_u8(b["encoded"])}
}};
static const uint8_t BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES] = {{
{format_u8(c["encoded"])}
}};

static inline int32_t bb420_sample_at(uint32_t track, uint32_t idx)
{{
    uint8_t code;
    if (idx >= BB_CHOP_BREAK_FRAMES) return 0;
    if (track == 0u) code = BB420_SOURCE_A[idx];
    else if (track == 1u) code = BB420_SOURCE_B[idx];
    else code = BB420_SOURCE_C[idx];
    return (int32_t)BB420_ULAW_DECODE[code];
}}
'''


def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.2 {why} anchor count is {n}, expected 1")
    return src.replace(old, new, 1)


def patch_generated_source(main: str, bank: list[dict]) -> str:
    main, n = re.subn(r"#define BB_CHOP_BREAK_RATE \d+u", f"#define BB_CHOP_BREAK_RATE {SOURCE_RATE}u", main, count=1)
    if n != 1: raise SystemExit("STOP: Beta 4.2 break-rate macro missing")
    main, n = re.subn(r"#define BB_CHOP_BREAK_BPM \d+u", f"#define BB_CHOP_BREAK_BPM {SOURCE_BPM}u", main, count=1)
    if n != 1: raise SystemExit("STOP: Beta 4.2 break-BPM macro missing")
    main, n = re.subn(r"#define BB_CHOP_BREAK_FRAMES \d+u", f"#define BB_CHOP_BREAK_FRAMES {SOURCE_FRAMES}u", main, count=1)
    if n != 1: raise SystemExit("STOP: Beta 4.2 break-frame macro missing")

    main = replace_once(main, '"B-BOY BREAK 01"', '"ABC SOUL FUNK BANK"', "source-name marker")
    main = replace_once(main, '"22050 BREAK PCM16"', '"14400 ULAW8 MONO"', "source-format marker")
    main = replace_once(main, '"SAMPLE A BREAK01"', '"TRACK A DRUM LOOP"', "track-A marker")
    main = replace_once(main, '"SHARED BREAK PCM TEST SOURCE"', '"DISTINCT SOURCE PER TRACK"', "track-source marker")
    main = replace_once(main, '"BBOY STARTUP 910"', '"BBOY STARTUP 920"', "startup identity marker")

    # The original 3.9 global +/-12 chop-tune table is no longer referenced by
    # the 4.1 per-track engine.  Clang correctly reports it unused in 4.2, so
    # remove that dead inherited table after the 4.1 materialiser/gates have run.
    old_global_tune = re.search(r"static const uint32_t BB_CHOP_TUNE_STEP_Q16\[25\] = \{.*?\n\};\n", main, re.S)
    if not old_global_tune:
        raise SystemExit("STOP: Beta 4.2 inherited global +/-12 chop tune table not found")
    main = main[:old_global_tune.start()] + main[old_global_tune.end():]

    # Replace the inherited 22.05 kHz editor tune table after its own 4.1
    # materialiser has passed, so the original hardware-proven gates stay intact.
    tune_vals = tune_table_q16()
    tune_text = "\n".join(
        "    " + ",".join(str(v) + "u" for v in tune_vals[i:i + 8]) + ","
        for i in range(0, len(tune_vals), 8)
    )
    tm = re.search(r"static const uint32_t BB40_TUNE_STEP_Q16\[73\] = \{.*?\n\};", main, re.S)
    if not tm:
        raise SystemExit("STOP: Beta 4.2 inherited tune table not found")
    tune_repl = "static const uint32_t BB40_TUNE_STEP_Q16[73] = {\n" + tune_text + "\n};"
    main = main[:tm.start()] + tune_repl + main[tm.end():]

    pat = r"static const int16_t BB_BREAK_PCM\[BB_CHOP_BREAK_FRAMES\] = \{.*?\n\};"
    m = re.search(pat, main, re.S)
    if not m:
        raise SystemExit("STOP: Beta 4.2 inherited Break 01 PCM array not found")
    main = main[:m.start()] + source_c(bank) + main[m.end():]

    # The inherited Beta 3.9 array was followed by a compile-time size assertion
    # that indexes BB_BREAK_PCM[0].  Once the shared PCM array is replaced by
    # three encoded sources, that assertion is both stale and uncompilable.
    # Replace it with equivalent compile-time geometry checks for every source.
    old_size_assert = '''_Static_assert(sizeof(BB_BREAK_PCM) / sizeof(BB_BREAK_PCM[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 4.2 break frame count");'''
    new_size_assert = '''_Static_assert(sizeof(BB420_SOURCE_A) / sizeof(BB420_SOURCE_A[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 4.2 source A frame count");
_Static_assert(sizeof(BB420_SOURCE_B) / sizeof(BB420_SOURCE_B[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 4.2 source B frame count");
_Static_assert(sizeof(BB420_SOURCE_C) / sizeof(BB420_SOURCE_C[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 4.2 source C frame count");'''
    main = replace_once(main, old_size_assert, new_size_assert, "three-source size assertions")

    bounds = equal_bounds()
    bounds_text = "\n".join(
        "    " + ",".join(str(v) + "u" for v in bounds[i:i + 8]) + ","
        for i in range(0, len(bounds), 8)
    )
    bm = re.search(r"static const uint32_t BB_CHOP_START\[BB_CHOP_COUNT \+ 1u\] = \{.*?\n\};", main, re.S)
    if not bm:
        raise SystemExit("STOP: Beta 4.2 inherited boundary table not found")
    repl = "static const uint32_t BB_CHOP_START[BB_CHOP_COUNT + 1u] = {\n" + bounds_text + "\n};"
    main = main[:bm.start()] + repl + main[bm.end():]

    # Migrate EVERY live read of the inherited shared PCM array.  The first
    # 4.2 overlay used four exact string replacements; that was too brittle
    # because inherited materialisation can format an otherwise-identical read
    # differently.  Enumerate the old indexed reads instead and allow only the
    # three proven index expressions used by preview/wave/playback.  The inherited
    # BB_BREAK_PCM[0] size assertion has already been migrated above and must not
    # reach this live-read pass.
    old_reads = list(re.finditer(r"BB_BREAK_PCM\s*\[\s*([^\]]+?)\s*\]", main))
    if not old_reads:
        raise SystemExit("STOP: Beta 4.2 found no inherited BB_BREAK_PCM reads to migrate")
    exprs = []
    for mread in old_reads:
        expr = re.sub(r"\s+", " ", mread.group(1).strip())
        exprs.append(expr)
    allowed_exprs = {"idx", "idx + 1u", "p"}
    unknown = sorted(set(exprs) - allowed_exprs)
    if unknown:
        raise SystemExit(f"STOP: Beta 4.2 unknown inherited BB_BREAK_PCM index expression(s): {unknown}")
    if len(old_reads) < 6:
        raise SystemExit(f"STOP: Beta 4.2 expected at least six inherited live PCM reads; found {len(old_reads)}: {exprs}")

    def migrate_old_read(match: re.Match) -> str:
        expr = re.sub(r"\s+", " ", match.group(1).strip())
        if expr == "idx":
            return "bb420_sample_at((uint32_t)bb410_active_track, idx)"
        if expr == "idx + 1u":
            return "bb420_sample_at((uint32_t)bb410_active_track, idx + 1u)"
        if expr == "p":
            return "bb420_sample_at((uint32_t)bb410_active_track, p)"
        raise SystemExit(f"STOP: Beta 4.2 internal migration missed BB_BREAK_PCM[{expr}]")

    main = re.sub(r"BB_BREAK_PCM\s*\[\s*([^\]]+?)\s*\]", migrate_old_read, main)

    # Track playback must retain source identity even after UI switches.
    main = replace_once(
        main,
        "static int32_t bb_chop_render_voice(bb_chop_voice_t *v, int32_t extra_gain_q15)",
        "static int32_t bb_chop_render_voice(uint32_t track, bb_chop_voice_t *v, int32_t extra_gain_q15)",
        "track-aware render signature",
    )
    engine_start = main.index("static int32_t bb_chop_render_voice(uint32_t track")
    engine_end = main.index("static __attribute__((noinline,used)) uint32_t bb410_chop_active_count", engine_start)
    eng = main[engine_start:engine_end]
    active_accessor = "bb420_sample_at((uint32_t)bb410_active_track,"
    if active_accessor not in eng:
        raise SystemExit("STOP: Beta 4.2 playback renderer has no migrated source accessor")
    eng = eng.replace(active_accessor, "bb420_sample_at(track,")
    if "bb410_active_track" in eng:
        raise SystemExit("STOP: Beta 4.2 playback renderer still depends on active UI track")
    main = main[:engine_start] + eng + main[engine_end:]
    main = main.replace("bb_chop_render_voice(&bb_chop_current[t], 32767)", "bb_chop_render_voice(t, &bb_chop_current[t], 32767)")
    main = main.replace("bb_chop_render_voice(&bb_chop_tail[t], g)", "bb_chop_render_voice(t, &bb_chop_tail[t], g)")

    perf_anchor = '''    bb903_text(px,sy,24,168,"TOP3 SELECT",BB_WHITE,1); bb903_text(px,sy,114,168,tr,BB_CYAN,1);'''
    perf_repl = '''    bb903_text(px,sy,24,168,"TOP3 SELECT",BB_WHITE,1); bb903_text(px,sy,114,168,tr,BB_CYAN,1);
    if (bb410_active_track==0u) bb903_text(px,sy,24,184,"SOURCE  DRUMS",BB_GREEN,1);
    else if (bb410_active_track==1u) bb903_text(px,sy,24,184,"SOURCE  GUITAR",BB_GREEN,1);
    else bb903_text(px,sy,24,184,"SOURCE  BASS",BB_GREEN,1);'''
    main = replace_once(main, perf_anchor, perf_repl, "performance source label")

    edit_anchor = '''    if (bb40_edit_stage==BB40_STAGE_TRIM) bb903_text(px,sy,8,10,head1,BB_WHITE,1);
    else bb903_text(px,sy,8,10,head2,BB_WHITE,1);'''
    edit_repl = '''    if (bb40_edit_stage==BB40_STAGE_TRIM) bb903_text(px,sy,8,10,head1,BB_WHITE,1);
    else bb903_text(px,sy,8,10,head2,BB_WHITE,1);
    if (bb410_active_track==0u) bb903_text(px,sy,8,30,"DRUMS",BB_CYAN,1);
    else if (bb410_active_track==1u) bb903_text(px,sy,8,30,"GUITAR",BB_CYAN,1);
    else bb903_text(px,sy,8,30,"BASS",BB_CYAN,1);'''
    main = replace_once(main, edit_anchor, edit_repl, "editor source label")
    return main


def validate_beta42_source(src: str, bank: list[dict]) -> None:
    required = [
        '"ABC DISTINCT SOURCE BANK"', '"14400 ULAW8 MONO"', '"THREE FULL 90BPM LOOPS"',
        '"A DRUM SF_BEATC90_07"', '"B GTR SF_CHOPGTR90C_03"', '"C BASS SF_MRONBASS90C_02"',
        '"DISTINCT SOURCE PER TRACK"', "BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]",
        "BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES]", "BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]",
        "BB420_ULAW_DECODE[256]", "bb420_sample_at", "#define BB_CHOP_BREAK_RATE 14400u",
        "#define BB_CHOP_BREAK_BPM 90u", "#define BB_CHOP_BREAK_FRAMES 76800u",
        "bb_chop_render_voice(uint32_t track", "bb_chop_render_voice(t, &bb_chop_current[t], 32767)",
        '"SOURCE  DRUMS"', '"SOURCE  GUITAR"', '"SOURCE  BASS"',
        'sizeof(BB420_SOURCE_A) / sizeof(BB420_SOURCE_A[0])',
        'sizeof(BB420_SOURCE_B) / sizeof(BB420_SOURCE_B[0])',
        'sizeof(BB420_SOURCE_C) / sizeof(BB420_SOURCE_C[0])',
        '"BBOY STARTUP 920"',
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.2 source-bank gates missing: {missing}")
    stale = [x for x in ('"B-BOY BREAK 01"', '"SHARED BREAK PCM TEST SOURCE"', '"22050 BREAK PCM16"', '"BBOY STARTUP 910"') if x in src]
    if "BB_CHOP_TUNE_STEP_Q16" in src:
        raise SystemExit("STOP: Beta 4.2 obsolete global +/-12 chop tune table survived")
    stale_reads = list(re.finditer(r"BB_BREAK_PCM\s*\[", src))
    if stale_reads:
        contexts = [src[max(0,m.start()-45):m.start()+90].replace("\n", " ") for m in stale_reads[:4]]
        raise SystemExit(f"STOP: Beta 4.2 stale BB_BREAK_PCM read survived: {contexts}")
    if stale:
        raise SystemExit(f"STOP: Beta 4.2 stale shared-source marker survived: {stale}")

    for item in bank:
        sym = f"BB420_SOURCE_{item['letter']}"
        m = re.search(rf"static const uint8_t {sym}\[BB_CHOP_BREAK_FRAMES\] = \{{(.*?)\n\}};", src, re.S)
        if not m:
            raise SystemExit(f"STOP: Beta 4.2 {sym} missing")
        got = bytes(int(x) for x in re.findall(r"\d+", m.group(1)))
        if got != item["encoded"]:
            raise SystemExit(f"STOP: Beta 4.2 {sym} differs from source conversion")

    dm = re.search(r"BB420_ULAW_DECODE\[256\] = \{(.*?)\n\};", src, re.S)
    if not dm or [int(x) for x in re.findall(r"-?\d+", dm.group(1))] != decode_table():
        raise SystemExit("STOP: Beta 4.2 mu-law decode table changed")

    tm = re.search(r"BB40_TUNE_STEP_Q16\[73\] = \{(.*?)\n\};", src, re.S)
    if not tm:
        raise SystemExit("STOP: Beta 4.2 source-rate tune table missing")
    vals = [int(x) for x in re.findall(r"\d+", tm.group(1))]
    ref = tune_table_q16()
    if vals != ref or vals[36] != int(round(65536.0 * SOURCE_RATE / 44100.0)):
        raise SystemExit("STOP: Beta 4.2 tune table is not source-rate-correct")


def materialise_beta42():
    hashes = ORIG_MATERIALISE()
    bank = source_bank()
    main_path = GEN / "bboy_beta42.c"
    main = patch_generated_source(main_path.read_text(), bank)
    main_path.write_text(main)

    DXBANK["validate_bank_source"](main)
    drums = DRUM["read_bank"]()
    DRUM["validate_bank_source"](main, drums)
    validate_beta42_source(main, bank)

    hashes["bboy_beta42.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    for item in bank:
        hashes[f"source_{item['letter'].lower()}_wav_sha256"] = item["raw_sha256"]
        hashes[f"source_{item['letter'].lower()}_ulaw_sha256"] = item["encoded_sha256"]
    return hashes


SEED["materialise_beta42"] = materialise_beta42


def write_report(pkgmeta: dict, buildmeta: dict, bank: list[dict], output: Path, stock: Path) -> None:
    lines = [
        "FM-1 B-BOY HARDWARE BETA 4.2 - THREE-SOURCE SAMPLE BANK ALPHA - BUILD REPORT",
        "==========================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {pkgmeta['product']}",
        f"Package SHA256:  {pkgmeta['package_sha256']}",
        f"Package bytes:   {pkgmeta['package_bytes']}",
        f"App bytes:       {pkgmeta['app_bytes']} / {pkgmeta['app_slot']} stock slot",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {pkgmeta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        f"Dexed/msfa ref:  {SEED['DEXED_REF']}",
        "",
        "THREE SOURCE BANK",
        "-----------------",
        f"Storage: {SOURCE_RATE} Hz mono 8-bit mu-law; {SOURCE_FRAMES} frames / 5.333 s each",
    ]
    for item in bank:
        lines += [
            f"Track {item['letter']}: {item['label']} - {item['relpath']}",
            f"  WAV SHA256:     {item['raw_sha256']}",
            f"  encoded SHA256: {item['encoded_sha256']}",
        ]
    lines += [
        "",
        "BETA 4.2 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven FM-1_910 A/B/C track architecture retained",
        "PASS - A/B/C now reference three distinct full-length source payloads",
        "PASS - source WAV identity frozen by SHA256",
        "PASS - all source WAVs are 5.333 s / two bars at 90 BPM",
        "PASS - A stereo source downmix is deterministic; B/C are mono",
        "PASS - each source is peak-normalised, resampled to 14.4 kHz and mu-law encoded deterministically",
        "PASS - three encoded payloads are distinct and each exactly 76800 bytes",
        "PASS - random-access mu-law decode supports arbitrary trim/chop starts",
        "PASS - zero-semitone Q16 playback step is corrected for 14.4 -> 44.1 kHz",
        "PASS - waveform display decodes the active track's actual source",
        "PASS - preview audition decodes the active track's actual source",
        "PASS - each playback voice decodes its owning track even after UI switches tracks",
        "PASS - independent trim/chop/tune/level/link/zoom state retained for A/B/C",
        "PASS - independent mono current/tail voice pair retained for A/B/C",
        "PASS - hardware-proven double-buffered 240x24 strip UI retained",
        "PASS - normal_loop contains no direct LCD calls",
        "PASS - nonblocking LCD DMA and deferred strip scheduler retained",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA app writes restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key ignored",
        "PASS - usb_update_mode key absent",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "BETA 4.2 HARDWARE TEST",
        "----------------------",
        "1. Enter EDIT and select A/B/C: screen source label must read DRUMS/GUITAR/BASS.",
        "2. Audition MASTER on each track: A must be drums, B guitar, C bass.",
        "3. Try 8/16/24 chop modes on each source and confirm waveform/chops follow the selected source.",
        "4. Give each track different trim/chop/tune settings and verify state recall when switching.",
        "5. Exit EDIT, enter FX Chop, select A then play chops; switch to B/C and confirm each source follows.",
        "6. Trigger long 8-chop slices from A, B and C in succession: all three must overlap.",
        "7. Retrigger one track repeatedly: only that track should crossfade/restart.",
        "8. Rapid track switching/chopping must retain FM-1_903 smooth UI and stable LEDs/audio.",
        "",
        "BETA 4.2 LIMITS",
        "---------------",
        "The three source loops are still compiled into firmware; USB sample upload/storage comes later.",
        "Source storage is intentionally 14.4 kHz 8-bit mu-law to fit three complete loops in the stock app slot.",
        "Each sampler track remains mono internally; A/B/C can overlap each other.",
        "Edits remain RAM-only; persistence is not part of this build.",
        "No sampler sequencer lane yet.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until .fwsc + Beta42 build report + Beta42 preflight have been independently reviewed.",
        "",
    ]
    (BUILD / "Beta42_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    bank = source_bank()
    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()
    src = (GEN / "bboy_beta42.c").read_text()
    validate_beta42_source(src, bank)

    required_markers = [
        b"PATCH BANK 5", b"SAMPLER ALPHA", b"DRUM BANK 8", b"CHOP MODE 24",
        b"SAMPLER EDIT ALPHA", b"DESKTOP CONTROL MAP", b"MASTER TRIM", b"CHOP EDIT",
        b"COOPERATIVE LCD DMA", b"STOCK STYLE STRIP UI", b"DOUBLE 240X24 RGB565",
        b"NONBLOCKING LCD DMA", b"DEFERRED STRIP FLUSH", b"START ORANGE END YELLOW",
        b"BBOY STARTUP 920", b"SAMPLER TRACKS A B C", b"THREE INDEPENDENT CHOP VOICES",
        b"DISTINCT SOURCE PER TRACK", b"ABC DISTINCT SOURCE BANK", b"14400 ULAW8 MONO",
        b"THREE FULL 90BPM LOOPS", b"A DRUM SF_BEATC90_07", b"B GTR SF_CHOPGTR90C_03",
        b"C BASS SF_MRONBASS90C_02",
    ]
    missing = [m.decode("ascii") for m in required_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 4.2 linked markers missing: {missing}")
    for item in bank:
        if item["encoded"] not in app_image:
            raise SystemExit(f"STOP: exact Beta 4.2 source {item['letter']} payload missing from linked app")
        if app_image.count(item["encoded"]) != 1:
            raise SystemExit(f"STOP: Beta 4.2 source {item['letter']} payload is duplicated in linked app")
    if b"B-BOY BREAK 01" in app_image:
        raise SystemExit("STOP: stale shared Break 01 identity survived into Beta 4.2")
    if b"usb_update_mode" in app_image:
        raise SystemExit("STOP: mask-ROM usb_update_mode key reappeared")

    elf = BUILD / "bboy_beta42.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    for sym in (
        "bb_chop_trigger", "bb40_preview_mix_one", "bb40_master_boundary", "bb40_slice_boundary",
        "bb40_boot_splash", "bb903_render_strip", "bb903_ui_service", "bb410_track_select",
        "bb410_chop_active_count",
    ):
        if not re.search(r"\b" + re.escape(sym) + r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 4.2 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta42.fwsc"
    output.write_bytes(candidate)
    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run([sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (BUILD / "Beta42_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 4.2 candidate")

    write_report(pkgmeta, buildmeta, bank, output, stock)
    print(f"Beta 4.2 source:   {GEN}")
    print(f"Beta 4.2 app:      {BUILD / 'bboy_beta42.bin'}")
    print(f"Beta 4.2 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta42_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta42_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta42 build report + Beta42 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
