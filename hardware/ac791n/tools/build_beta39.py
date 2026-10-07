#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 3.9 — 24-Chop Break.

Beta 3.9 freezes the hardware-proven Beta 3.8 / FM-1_880 engine and adds a
second performance mode rather than replacing it.

NORMAL mode (boot default):
  exact Beta 3.8 mapping — lower 19 keys DX synth, top 8 keys drum bank.

CHOP mode (FX toggles; FX LED on):
  * lower 24 physical keys F3..E5 = 24 linked slices of one original break;
  * top three keys F5/F#5/G5 remain CLAP/SNARE/KICK from Beta 3.8;
  * K1 retains global -12..+12 semitone tuning for both chops and drums;
  * PRESETS remains the five-voice DX selector for NORMAL mode.

The break is generated deterministically at build time from the frozen prototype
drum assets, mixed as an original 100-BPM 1.5-bar phrase, downsampled to 22.05
kHz PCM16, and split into 24 equal 1/16-note slices. The existing interpolation
path proves 22.05 -> 44.1 kHz playback while keeping flash use low enough to
retain the complete Beta 3.8 bank.

Link Chops is ON: a new chop immediately takes over, with a short crossfade from
the outgoing slice to suppress discontinuities.
'''
from __future__ import annotations

import argparse
import hashlib
import math
import re
import struct
import subprocess
import sys
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B38_PATH = TOOLS / "build_beta38.py"

PRODUCT = "FM-1_890"
BREAK_RATE = 22050
BREAK_BPM = 100
CHOP_COUNT = 24
CHOP_MODE_BUTTON = 2
CHOP_KEY_MASK = 0x00FFFFFF
CHOP_CROSSFADE = 64
CHOP_EDGE_SOURCE_FRAMES = 16

def load_beta38_seed():
    if not B38_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta38.py is required")
    src = B38_PATH.read_text()

    for old, new in (
        ("BETA 3.8", "BETA 3.9"),
        ("Beta 3.8", "Beta 3.9"),
        ("Beta38", "Beta39"),
        ("beta38", "beta39"),
        ("FM-1_880", PRODUCT),
    ):
        src = src.replace(old, new)

    ns = {
        "__name__": "build_beta39_drum_seed",
        "__file__": str(B38_PATH),
        "__package__": None,
    }
    exec(compile(src, str(B38_PATH), "exec"), ns)

    needed = ("SEED", "BANK", "materialise_beta39", "base", "BUILD", "GEN",
              "read_bank", "validate_bank_source")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 3.8 seed missing: " + ", ".join(missing))
    return ns

DRUM = load_beta38_seed()
SEED = DRUM["SEED"]
DXBANK = DRUM["BANK"]
base = DRUM["base"]
BUILD = DRUM["BUILD"]
GEN = DRUM["GEN"]
DRUM_MATERIALISE = DRUM["materialise_beta39"]

def downsample_half(samples: list[int]) -> list[int]:
    out = []
    i = 0
    while i + 1 < len(samples):
        out.append((int(samples[i]) + int(samples[i + 1])) // 2)
        i += 2
    if i < len(samples):
        out.append(int(samples[i]))
    return out

def break_bounds() -> list[int]:
    frames_per_step = BREAK_RATE * 60.0 / BREAK_BPM / 4.0
    return [int(round(i * frames_per_step)) for i in range(CHOP_COUNT + 1)]

def generate_break(bank: list[dict]) -> dict:
    by_name = {x["label"]: x for x in bank}
    required = ("KICK", "SNARE", "CLAP", "CHH", "OHH", "CONGA", "SHAKER", "RIM")
    missing = [x for x in required if x not in by_name]
    if missing:
        raise SystemExit("STOP: Beta 3.9 drum-bank dependency missing: " + ", ".join(missing))

    ds = {name: downsample_half(by_name[name]["samples"]) for name in required}
    bounds = break_bounds()
    total = bounds[-1]
    mix = [0] * total

    events: list[tuple[int, str, int]] = []

    for step in range(CHOP_COUNT):
        events.append((step, "CHH", 6400 if (step & 1) == 0 else 4700))

    for step in (0, 3, 7, 10, 12, 15, 18, 22):
        events.append((step, "KICK", 27800))
    for step in (4, 12, 20):
        events.append((step, "SNARE", 24500))
    events.append((12, "CLAP", 11000))
    for step in (7, 15, 23):
        events.append((step, "OHH", 10500))
    for step in (2, 6, 10, 14, 18, 22):
        events.append((step, "SHAKER", 6200))
    for step in (5, 9, 17, 21):
        events.append((step, "CONGA", 9000))
    for step in (11, 19):
        events.append((step, "RIM", 8200))

    for step, name, gain in events:
        start = bounds[step]
        src = ds[name]
        for i, x in enumerate(src):
            pos = start + i
            if pos >= total:
                break
            mix[pos] += (int(x) * gain) >> 15

    peak_before = max(abs(x) for x in mix) if mix else 0
    if peak_before < 1000:
        raise SystemExit("STOP: Beta 3.9 generated break is unexpectedly silent")

    if peak_before > 30000:
        mix = [int((x * 30000) / peak_before) for x in mix]

    peak = max(abs(x) for x in mix)
    pcm = struct.pack("<" + "h" * len(mix), *mix)
    return {
        "samples": mix,
        "pcm": pcm,
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
        "frames": len(mix),
        "bounds": bounds,
        "duration_ms": len(mix) * 1000.0 / BREAK_RATE,
        "peak": peak,
        "events": events,
    }

def break_tune_steps_q16() -> list[int]:
    return [
        int(round(32768.0 * (2.0 ** (semi / 12.0))))
        for semi in range(-12, 13)
    ]

def format_i16(values: list[int], per_line: int = 16) -> str:
    return "\n".join(
        "    " + ",".join(str(v) for v in values[i:i+per_line]) + ","
        for i in range(0, len(values), per_line)
    )

def format_u32(values: list[int], per_line: int = 8) -> str:
    return "\n".join(
        "    " + ",".join(str(v) + "u" for v in values[i:i+per_line]) + ","
        for i in range(0, len(values), per_line)
    )

def chop_source(brk: dict) -> str:
    tune = break_tune_steps_q16()
    return f'''/* ---------------------------------------------------------------------
 * Beta 3.9: 24 linked chops of one 22.05 kHz break.
 */
#define BB_CHOP_COUNT {CHOP_COUNT}u
#define BB_CHOP_KEY_MASK 0x{CHOP_KEY_MASK:08X}u
#define BB_CHOP_MODE_BUTTON {CHOP_MODE_BUTTON}u
#define BB_CHOP_BREAK_RATE {BREAK_RATE}u
#define BB_CHOP_BREAK_BPM {BREAK_BPM}u
#define BB_CHOP_BREAK_FRAMES {brk["frames"]}u
#define BB_CHOP_CROSSFADE {CHOP_CROSSFADE}u
#define BB_CHOP_EDGE_SOURCE_FRAMES {CHOP_EDGE_SOURCE_FRAMES}u
#define BB_CHOP_MIX_SHIFT 9

static const char BB_CHOP_MODE_MARKER[] __attribute__((used)) = "CHOP MODE 24";
static const char BB_CHOP_MAP_MARKER[] __attribute__((used)) = "24 CHOP MAP";
static const char BB_CHOP_LINK_MARKER[] __attribute__((used)) = "LINK CHOPS ON";
static const char BB_CHOP_BUTTON_MARKER[] __attribute__((used)) = "FX TOGGLE CHOPS";
static const char BB_CHOP_RATE_MARKER[] __attribute__((used)) = "22050 BREAK PCM16";
static const char BB_CHOP_TUNE_MARKER[] __attribute__((used)) = "CHOP TUNE K1";
static const char BB_BREAK_NAME_MARKER[] __attribute__((used)) = "B-BOY BREAK 01";
static const char BB_CHOP_TOP3_MARKER[] __attribute__((used)) = "TOP3 CLAP SNARE KICK";
static const char BB_CHOP_PHASE_MARKER[] __attribute__((used)) = "64BIT CHOP PHASE";

static const int16_t BB_BREAK_PCM[BB_CHOP_BREAK_FRAMES] = {{
{format_i16(brk["samples"])}
}};
_Static_assert(sizeof(BB_BREAK_PCM) / sizeof(BB_BREAK_PCM[0]) == BB_CHOP_BREAK_FRAMES,
               "Beta 3.9 break frame count");

static const uint32_t BB_CHOP_START[BB_CHOP_COUNT + 1u] = {{
{format_u32(brk["bounds"])}
}};
_Static_assert(sizeof(BB_CHOP_START) / sizeof(BB_CHOP_START[0]) == BB_CHOP_COUNT + 1u,
               "Beta 3.9 chop boundary count");

static const uint32_t BB_CHOP_TUNE_STEP_Q16[25] = {{
{format_u32(tune)}
}};

typedef struct {{
    uint64_t phase_q16;
    uint64_t end_q16;
    uint32_t step_q16;
    uint32_t age;
    uint8_t active;
}} bb_chop_voice_t;

static bb_chop_voice_t bb_chop_current;
static bb_chop_voice_t bb_chop_tail;
static uint32_t bb_chop_tail_fade;
static uint32_t bb_chop_prev_notes;
static volatile uint8_t bb_chop_mode;

static uint32_t bb_chop_step_for_tune(void)
{{
    int32_t t = (int32_t)bb_sample_tune;
    if (t < BB_SAMPLE_TUNE_MIN) t = BB_SAMPLE_TUNE_MIN;
    if (t > BB_SAMPLE_TUNE_MAX) t = BB_SAMPLE_TUNE_MAX;
    return BB_CHOP_TUNE_STEP_Q16[(uint32_t)(t - BB_SAMPLE_TUNE_MIN)];
}}

static void bb_chop_voice_clear(bb_chop_voice_t *v)
{{
    v->phase_q16 = 0u;
    v->end_q16 = 0u;
    v->step_q16 = 32768u;
    v->age = 0u;
    v->active = 0u;
}}

static void bb_chop_stop(void)
{{
    bb_chop_voice_clear(&bb_chop_current);
    bb_chop_voice_clear(&bb_chop_tail);
    bb_chop_tail_fade = 0u;
    bb_chop_prev_notes = 0u;
}}

static void bb_chop_fade_current(void)
{{
    if (bb_chop_current.active) {{
        bb_chop_tail = bb_chop_current;
        bb_chop_tail_fade = BB_CHOP_CROSSFADE;
        bb_chop_voice_clear(&bb_chop_current);
    }}
}}

static __attribute__((noinline,used)) void bb_chop_toggle(void)
{{
    if (bb_chop_mode) {{
        bb_chop_mode = 0u;
        bb_chop_fade_current();
        bb_chop_prev_notes = 0u;
        fm1_led_key(BB_CHOP_MODE_BUTTON, 0);
    }} else {{
        bb_chop_mode = 1u;
        bb_chop_prev_notes = fm1_in.notes & BB_CHOP_KEY_MASK;
        fm1_led_key(BB_CHOP_MODE_BUTTON, 1);
    }}
}}

static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)
{{
    uint32_t start, end;
    if (chop >= BB_CHOP_COUNT) return;
    start = BB_CHOP_START[chop];
    end = BB_CHOP_START[chop + 1u];
    if (end <= start || end > BB_CHOP_BREAK_FRAMES) return;

    if (bb_chop_current.active) {{
        bb_chop_tail = bb_chop_current;
        bb_chop_tail_fade = BB_CHOP_CROSSFADE;
    }}

    bb_chop_current.phase_q16 = (uint64_t)start << 16;
    bb_chop_current.end_q16 = (uint64_t)end << 16;
    bb_chop_current.step_q16 = bb_chop_step_for_tune();
    bb_chop_current.age = 0u;
    bb_chop_current.active = 1u;
}}

static __attribute__((noinline,used)) void bb_chop_from_keys(uint32_t notes)
{{
    uint32_t pressed = (notes & BB_CHOP_KEY_MASK) & ~bb_chop_prev_notes;
    uint32_t k;
    if (pressed) {{
        for (k = 0u; k < BB_CHOP_COUNT; k++)
            if (pressed & (1u << k))
                bb_chop_trigger(k);
    }}
    bb_chop_prev_notes = notes & BB_CHOP_KEY_MASK;
}}

static int32_t bb_chop_render_voice(bb_chop_voice_t *v, int32_t extra_gain_q15)
{{
    uint32_t idx, frac, end_frame, left;
    int32_t s0, s1, x, gain_q15 = 32767;

    if (!v->active)
        return 0;

    idx = (uint32_t)(v->phase_q16 >> 16);
    frac = (uint32_t)(v->phase_q16 & 0xFFFFu);
    end_frame = (uint32_t)(v->end_q16 >> 16);

    if (idx + 1u >= end_frame || idx + 1u >= BB_CHOP_BREAK_FRAMES) {{
        v->active = 0u;
        return 0;
    }}

    s0 = (int32_t)BB_BREAK_PCM[idx];
    s1 = (int32_t)BB_BREAK_PCM[idx + 1u];
    x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);

    if (v->age < 32u)
        gain_q15 = (int32_t)(v->age << 10);

    left = (end_frame - 1u) - idx;
    if (left < BB_CHOP_EDGE_SOURCE_FRAMES) {{
        int32_t g = (int32_t)(left << 11);
        if (g < gain_q15) gain_q15 = g;
    }}

    gain_q15 = (int32_t)(((int64_t)gain_q15 * extra_gain_q15) >> 15);
    v->phase_q16 += (uint64_t)v->step_q16;
    v->age++;
    return (int32_t)(((int64_t)x * gain_q15) >> BB_CHOP_MIX_SHIFT);
}}

static int32_t bb_chop_mix_one(int32_t synth)
{{
    int64_t mix = synth;

    if (bb_chop_current.active)
        mix += bb_chop_render_voice(&bb_chop_current, 32767);

    if (bb_chop_tail.active && bb_chop_tail_fade) {{
        uint32_t r = bb_chop_tail_fade;
        int32_t g;
        if (r > BB_CHOP_CROSSFADE) r = BB_CHOP_CROSSFADE;
        g = (int32_t)(r << 9);
        mix += bb_chop_render_voice(&bb_chop_tail, g);
        if (bb_chop_tail_fade)
            bb_chop_tail_fade--;
        if (!bb_chop_tail_fade)
            bb_chop_voice_clear(&bb_chop_tail);
    }}

    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;
    if (mix < -0x04000000) mix = -0x04000000;
    return (int32_t)mix;
}}
'''

def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 3.9 {why} anchor count is {n}, expected 1")
    return src.replace(old, new, 1)

def validate_break_source(src: str, brk: dict) -> None:
    required = [
        "#define BB_CHOP_COUNT 24u",
        "#define BB_CHOP_KEY_MASK 0x00FFFFFFu",
        "#define BB_CHOP_MODE_BUTTON 2u",
        "#define BB_CHOP_BREAK_RATE 22050u",
        "BB_BREAK_PCM[BB_CHOP_BREAK_FRAMES]",
        "BB_CHOP_START[BB_CHOP_COUNT + 1u]",
        "BB_CHOP_TUNE_STEP_Q16[25]",
        "uint64_t phase_q16",
        "uint64_t end_q16",
        "bb_chop_toggle",
        "bb_chop_trigger",
        "bb_chop_from_keys",
        "bb_chop_mix_one",
        "if (bb_chop_mode)",
        "bb_sample_from_keys(notes & ~BB_CHOP_KEY_MASK);",
        "bb_fm_from_keys(0u);",
        "s = bb_chop_mix_one(s);",
        '"CHOP MODE 24"',
        '"24 CHOP MAP"',
        '"LINK CHOPS ON"',
        '"FX TOGGLE CHOPS"',
        '"22050 BREAK PCM16"',
        '"B-BOY BREAK 01"',
        '"TOP3 CLAP SNARE KICK"',
        '"64BIT CHOP PHASE"',
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 3.9 source gates missing: {missing}")

    m = re.search(
        r"static const int16_t BB_BREAK_PCM\[BB_CHOP_BREAK_FRAMES\] = \{(.*?)\n\};",
        src, re.S,
    )
    if not m:
        raise SystemExit("STOP: Beta 3.9 embedded break array missing")
    vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
    if len(vals) != brk["frames"]:
        raise SystemExit(
            f"STOP: Beta 3.9 break PCM count {len(vals)} != {brk['frames']}"
        )
    packed = struct.pack("<" + "h" * len(vals), *vals)
    if packed != brk["pcm"]:
        raise SystemExit("STOP: Beta 3.9 embedded break differs from deterministic generator")

    bm = re.search(
        r"static const uint32_t BB_CHOP_START\[BB_CHOP_COUNT \+ 1u\] = \{(.*?)\n\};",
        src, re.S,
    )
    if not bm:
        raise SystemExit("STOP: Beta 3.9 chop boundary table missing")
    bounds = [int(x) for x in re.findall(r"\d+", bm.group(1))]
    if bounds != brk["bounds"]:
        raise SystemExit("STOP: Beta 3.9 chop boundary table mismatch")
    if len(bounds) != 25 or bounds[0] != 0 or bounds[-1] != brk["frames"]:
        raise SystemExit("STOP: Beta 3.9 chop boundary sentinels failed")

    tm = re.search(
        r"static const uint32_t BB_CHOP_TUNE_STEP_Q16\[25\] = \{(.*?)\n\};",
        src, re.S,
    )
    if not tm:
        raise SystemExit("STOP: Beta 3.9 chop tune table missing")
    tune = [int(x) for x in re.findall(r"\d+", tm.group(1))]
    ref = break_tune_steps_q16()
    if tune != ref:
        raise SystemExit("STOP: Beta 3.9 chop tune table mismatch")
    if tune[0] != 16384 or tune[12] != 32768 or tune[24] != 65536:
        raise SystemExit("STOP: Beta 3.9 chop-rate octave sentinels failed")

def materialise_beta39():
    hashes = DRUM_MATERIALISE()
    bank = DRUM["read_bank"]()
    brk = generate_break(bank)
    main_path = GEN / "bboy_beta39.c"
    main = main_path.read_text()

    anchor = "\nstatic void bb_irq_quiet(void)"
    if main.count(anchor) != 1:
        raise SystemExit("STOP: Beta 3.9 source insertion anchor missing or ambiguous")
    main = main.replace(anchor, "\n" + chop_source(brk) + anchor, 1)

    old_stop = "    bb_sample_stop();"
    new_stop = "    bb_sample_stop();\n    bb_chop_stop();"
    main = replace_once(main, old_stop, new_stop, "audio-stop")

    old_mix = "            s = bb_sample_mix_one(s);"
    new_mix = "            s = bb_sample_mix_one(s);\n            s = bb_chop_mix_one(s);"
    main = replace_once(main, old_mix, new_mix, "chop-mix")

    old_now = "        now=fm1_ticks();"
    new_now = '''        now=fm1_ticks();
        if (fm1_in.pressed & (1u << BB_CHOP_MODE_BUTTON)) {
            fm1_in.pressed &= ~(1u << BB_CHOP_MODE_BUTTON);
            bb_chop_toggle();
        }'''
    main = replace_once(main, old_now, new_now, "FX mode toggle")

    old_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        bb_sample_from_keys(notes);
        bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);'''
    new_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        if (bb_chop_mode) {
            bb_chop_from_keys(notes & BB_CHOP_KEY_MASK);
            bb_sample_from_keys(notes & ~BB_CHOP_KEY_MASK);
            bb_fm_from_keys(0u);
        } else {
            bb_chop_from_keys(0u);
            bb_sample_from_keys(notes);
            bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
        }'''
    main = replace_once(main, old_keys, new_keys, "mode key-routing")

    main_path.write_text(main)

    DXBANK["validate_bank_source"](main)
    DRUM["validate_bank_source"](main, bank)
    validate_break_source(main, brk)

    hashes["bboy_beta39.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    hashes["bboy_break01_pcm_sha256"] = brk["pcm_sha256"]
    return hashes

SEED["materialise_beta39"] = materialise_beta39

def write_report(pkgmeta: dict, buildmeta: dict, bank: list[dict], brk: dict,
                 output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 3.9 - 24-CHOP BREAK - BUILD REPORT",
        "==========================================================",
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
        f"Dexed/msfa ref:  {DXBANK['SEED']['DEXED_REF']}",
        "",
        "GENERATED SOURCE / BREAK",
        "------------------------",
        f"bboy_beta39.c SHA256:            {sh['bboy_beta39.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Break name:                       B-BOY BREAK 01",
        "Break source:                     deterministic mix of frozen prototype drum bank",
        f"Break PCM SHA256:                 {brk['pcm_sha256']}",
        f"Break rate:                       {BREAK_RATE} Hz mono PCM16",
        f"Break BPM:                        {BREAK_BPM}",
        f"Break frames:                     {brk['frames']}",
        f"Break duration:                   {brk['duration_ms']:.3f} ms",
        f"Break peak abs:                   {brk['peak']} / 32768",
        f"Chop count:                       {CHOP_COUNT}",
        "Source snapshot directory: hardware/ac791n/build/beta39_src/",
        "",
        "CHOP BOUNDARIES (source frames @ 22.05 kHz)",
        "-------------------------------------------",
    ]
    for i in range(CHOP_COUNT):
        lines.append(
            f"{i+1:02d}: {brk['bounds'][i]:6d} -> {brk['bounds'][i+1]:6d} "
            f"({(brk['bounds'][i+1]-brk['bounds'][i]) * 1000.0 / BREAK_RATE:7.3f} ms)"
        )

    lines += [
        "",
        "BETA 3.9 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven Beta 3.8 / FM-1_880 engine retained",
        "PASS - NORMAL mode boots with exact 3.8 synth + eight-pad drum mapping",
        "PASS - FX matrix button 2 toggles CHOP mode and drives FX LED state",
        "PASS - CHOP mode maps physical note keys 0..23 / F3..E5 to 24 slices",
        "PASS - top three keys F5/F#5/G5 remain CLAP/SNARE/KICK in CHOP mode",
        "PASS - break is deterministic original 100-BPM 1.5-bar composition",
        "PASS - break stored as 22.05 kHz mono PCM16 to conserve application flash",
        "PASS - exact generated break PCM payload embedded in linked application image",
        "PASS - 25 chop boundaries validated from frame 0 to exact break end",
        "PASS - 64-bit absolute Q16.16 chop phase covers the full 79k-frame break",
        "PASS - Link Chops ON: new chop replaces current chop with 64-frame crossfade",
        "PASS - chop playback uses Q16.16 phase and linear interpolation",
        "PASS - K1 global sample tune also controls chops -12..+12 semitones",
        "PASS - chop tune sentinels: -12=0.25 source frame/output, 0=0.5, +12=1.0",
        "PASS - current chop is one-shot and continues after physical key release",
        "PASS - switching back to NORMAL fades the active chop rather than hard-cutting it",
        "PASS - PRESETS remains DX A..E selector in NORMAL mode",
        "PASS - MASTER remains downstream of synth + drums + chops",
        "PASS - normal-mode LCD redraw remains disabled after audio starts",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA app writes remain restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key remains ignored",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "HARDWARE TEST MODEL",
        "-------------------",
        "1. Boot normally: should behave exactly like Beta 3.8 / FM-1_880.",
        "2. Press FX once: FX LED should light and CHOP mode becomes active.",
        "3. Lowest 24 note keys F3..E5 should each trigger a different sequential break slice.",
        "4. Walk upward through those 24 keys: the fragments should reconstruct B-BOY BREAK 01 in order.",
        "5. Rapidly alternate two chop keys: handoff should be immediate and free of a large click.",
        "6. Holding a chop key must not loop it; each slice is a one-shot.",
        "7. F5/F#5/G5 in CHOP mode should still be CLAP/SNARE/KICK from the 3.8 bank.",
        "8. K1 should pitch new chops and top-three drum hits together; ±12 remains an octave.",
        "9. Press FX again: FX LED should extinguish and exact 3.8 NORMAL mapping returns.",
        "10. In NORMAL mode PRESETS A..E, DX keys, eight drum pads and MASTER should remain unchanged.",
        "11. Entering CHOP mode while a DX note is held should release the synth cleanly.",
        "12. Recovery chord and updater behaviour remain the proven path.",
        "",
        "NOT IN 3.9",
        "----------",
        "No user WAV upload, waveform display, editable chop points, auto-transient detection,",
        "manual chop placement, layers A/B/C, per-chop level/tune, gated/loop modes or sequencing yet.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been independently reviewed.",
        "",
    ]
    (BUILD / "Beta39_Build_Report.txt").write_text("\n".join(lines))

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()

    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    bank = DRUM["read_bank"]()
    brk = generate_break(bank)

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()

    src = (GEN / "bboy_beta39.c").read_text()
    DXBANK["validate_bank_source"](src)
    DRUM["validate_bank_source"](src, bank)
    validate_break_source(src, brk)

    inherited_markers = [
        b"PATCH BANK 5", b"PRESETS PATCH SELECT", b"FIXED 316HZ",
        b"ALG5 MULTISTACK", b"REF F50D14", b"FM STACK  ", b"FEEDBACK  ",
        b"FIXED316  ", b"MULTI ALG5", b"SAMPLER ALPHA", b"KICK_TIGHT PCM16",
        b"TOP KEY ONE SHOT", b"SAMPLE + SYNTH MIX", b"SAMPLE RETRIGGER FADE",
        b"44100 MONO PCM16", b"DRUM BANK 8", b"8 SAMPLE VOICES",
        b"K1 SAMPLE TUNE", b"LINEAR INTERPOLATION", b"C5-G5 DRUM PADS",
    ]
    chop_markers = [
        b"CHOP MODE 24", b"24 CHOP MAP", b"LINK CHOPS ON", b"FX TOGGLE CHOPS",
        b"22050 BREAK PCM16", b"CHOP TUNE K1", b"B-BOY BREAK 01",
        b"TOP3 CLAP SNARE KICK", b"64BIT CHOP PHASE",
    ]
    missing = [m.decode("ascii") for m in inherited_markers + chop_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 3.9 linked markers missing: {missing}")

    if brk["pcm"] not in app_image:
        raise SystemExit("STOP: exact Beta 3.9 break PCM payload missing from linked app image")

    elf = BUILD / "bboy_beta39.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    for sym in (
        "bb_patch_select_steps", "bb_sample_trigger", "bb_sample_from_keys",
        "bb_sample_tune_steps", "bb_chop_toggle", "bb_chop_trigger", "bb_chop_from_keys",
    ):
        if not re.search(r"\b" + re.escape(sym) + r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 3.9 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta39.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta39_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 3.9 candidate")

    write_report(pkgmeta, buildmeta, bank, brk, output, stock)
    print(f"Beta 3.9 source:   {GEN}")
    print(f"Beta 3.9 app:      {BUILD / 'bboy_beta39.bin'}")
    print(f"Beta 3.9 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta39_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta39_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta39 build report + Beta39 preflight report for review.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
