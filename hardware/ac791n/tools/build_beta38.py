#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 3.8 — Drum Bank + Tune.

Beta 3.8 freezes the hardware-proven Beta 3.7 / FM-1_870 Sampler Alpha path
and expands it into the first multi-voice sample playback engine:

- eight repository drum WAVs embedded as 44.1 kHz mono PCM16;
- top eight physical keys C5..G5 are drum pads; G5 remains KICK_TIGHT;
- up to eight independent sample voices can sound together;
- lower 19 note keys retain the selected A..E DX synth;
- K1 encoder sets global sample tune -12..+12 semitones;
- each hit captures its tune at trigger time;
- Q16.16 phase + linear interpolation for variable-rate playback;
- per-pad click-safe retrigger fade and sample-edge fades;
- PRESETS remains the five-voice DX patch selector.

No chop map, trim, recording, upload, looping, layers or sampler UI yet.
'''
from __future__ import annotations

import argparse
import hashlib
import math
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
B37_PATH = TOOLS / "build_beta37.py"

PRODUCT = "FM-1_880"

# Physical note-key indices 19..26 are MIDI 72..79 = C5..G5.
FIRST_SAMPLE_KEY = 19
SAMPLE_PAD_COUNT = 8
TUNE_ENCODER = 2          # physical K1 from the pinned SLOOP panel mapping
TUNE_MIN = -12
TUNE_MAX = 12

# Ascending physical-key order. G5 / key 26 deliberately remains KICK_TIGHT
# as a hardware regression from Beta 3.7.
ASSETS = [
    ("RIM",       "assets/drums/prototype/12_RIM.wav",       "170d3b81d4c500d21eb3c22eba30687b2777af94", 48284),
    ("SHAKER",    "assets/drums/prototype/11_SHAKER.wav",    "69d73ccd5a9063279f12e4d1764f0ec925f411c5", 35388),
    ("CONGA",     "assets/drums/prototype/09_CONGA.wav",     "54ff546e65e4937181a13d10787327bbd903d91d", 31684),
    ("OHH",       "assets/drums/prototype/08_OHH.wav",       "b3412c75ff8f377092d516cc7536e429491451e8", 59138),
    ("CHH",       "assets/drums/prototype/06_CHH_TIGHT.wav", "f24442372c9a908fa9004106d52398630035e57b", 5964),
    ("CLAP",      "assets/drums/prototype/05_CLAP.wav",      "59c2d1ab3cb4a96c4cccf60e545064d55066517b", 53084),
    ("SNARE",     "assets/drums/prototype/03_SNARE_DRY.wav", "56e5714043e4553aa44508b4c195a3740b6e3055", 29116),
    ("KICK",      "assets/drums/prototype/01_KICK_TIGHT.wav","a3075452994759031e89100f7f7756e4537ed5e5", 28280),
]

def load_beta37_seed():
    if not B37_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta37.py is required")
    src = B37_PATH.read_text()

    # Promote the exact proven 3.7 builder in memory. This preserves all of the
    # 3.5/3.6/3.7 materialisation and safety gates under Beta 3.8 filenames.
    for old, new in (
        ("BETA 3.7", "BETA 3.8"),
        ("Beta 3.7", "Beta 3.8"),
        ("Beta37", "Beta38"),
        ("beta37", "beta38"),
        ("FM-1_870", PRODUCT),
    ):
        src = src.replace(old, new)

    ns = {
        "__name__": "build_beta38_alpha_seed",
        "__file__": str(B37_PATH),
        "__package__": None,
    }
    exec(compile(src, str(B37_PATH), "exec"), ns)

    needed = ("SEED", "BANK", "materialise_beta38", "base", "BUILD", "GEN")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 3.7 seed missing: " + ", ".join(missing))
    return ns

ALPHA = load_beta37_seed()
SEED = ALPHA["SEED"]
BANK = ALPHA["BANK"]
base = ALPHA["base"]
BUILD = ALPHA["BUILD"]
GEN = ALPHA["GEN"]
ALPHA_MATERIALISE = ALPHA["materialise_beta38"]

def git_blob_sha1(raw: bytes) -> str:
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()

def read_asset(label: str, relpath: str, expected_blob: str, expected_bytes: int) -> dict:
    path = ROOT / relpath
    if not path.is_file():
        raise SystemExit(f"STOP: Beta 3.8 sample asset missing: {relpath}")
    raw = path.read_bytes()
    if len(raw) != expected_bytes:
        raise SystemExit(
            f"STOP: Beta 3.8 {label} WAV byte size changed: {len(raw)} != {expected_bytes}"
        )
    blob = git_blob_sha1(raw)
    if blob != expected_blob:
        raise SystemExit(
            f"STOP: Beta 3.8 {label} Git blob changed: {blob} != {expected_blob}"
        )

    with wave.open(str(path), "rb") as w:
        channels = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        frames = w.getnframes()
        comptype = w.getcomptype()
        source_pcm = w.readframes(frames)

    if channels not in (1, 2) or width != 2 or rate != 44100 or comptype != "NONE":
        raise SystemExit(
            f"STOP: Beta 3.8 {label} must be 44.1 kHz mono/stereo PCM16 "
            f"(got ch={channels}, width={width}, rate={rate}, comp={comptype})"
        )
    if len(source_pcm) != frames * channels * 2:
        raise SystemExit(f"STOP: Beta 3.8 {label} source PCM payload length mismatch")

    source_samples = list(struct.unpack("<" + "h" * (frames * channels), source_pcm))
    if channels == 1:
        samples = source_samples
    else:
        # Deterministic stereo -> mono downmix used by the embedded sampler:
        # arithmetic mean of L/R with integer floor. The original WAV itself is
        # still frozen by Git blob identity, so a changed source cannot silently
        # alter the generated mono payload.
        samples = [
            (source_samples[i] + source_samples[i + 1]) // 2
            for i in range(0, len(source_samples), 2)
        ]

    pcm = struct.pack("<" + "h" * frames, *samples)
    peak = max(abs(x) for x in samples) if samples else 0
    if frames < 64 or peak < 1000:
        raise SystemExit(f"STOP: Beta 3.8 {label} sample appears invalid/silent")

    return {
        "label": label,
        "relpath": relpath,
        "expected_blob": expected_blob,
        "raw": raw,
        "blob_sha1": blob,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "source_channels": channels,
        "source_pcm_sha256": hashlib.sha256(source_pcm).hexdigest(),
        "pcm": pcm,
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
        "samples": samples,
        "frames": frames,
        "rate": rate,
        "peak": peak,
        "duration_ms": frames * 1000.0 / rate,
    }

def read_bank() -> list[dict]:
    return [read_asset(*a) for a in ASSETS]

def tune_steps_q16() -> list[int]:
    return [int(round(65536.0 * (2.0 ** (semi / 12.0)))) for semi in range(TUNE_MIN, TUNE_MAX + 1)]

def format_i16_array(samples: list[int], per_line: int = 16) -> str:
    return "\n".join(
        "    " + ",".join(str(v) for v in samples[i:i+per_line]) + ","
        for i in range(0, len(samples), per_line)
    )

def format_u32_array(values: list[int], per_line: int = 8) -> str:
    return "\n".join(
        "    " + ",".join(str(v) + "u" for v in values[i:i+per_line]) + ","
        for i in range(0, len(values), per_line)
    )

def c_symbol(label: str) -> str:
    return "BB_DRUM_" + re.sub(r"[^A-Z0-9]+", "_", label.upper())

def bank_source(bank: list[dict]) -> str:
    arrays = []
    ptrs = []
    lens = []
    names = []
    for item in bank:
        sym = c_symbol(item["label"])
        arrays.append(
            f"static const int16_t {sym}[{item['frames']}] = {{\n"
            + format_i16_array(item["samples"])
            + "\n};\n"
            + f'_Static_assert(sizeof({sym}) / sizeof({sym}[0]) == {item["frames"]}u, "{sym} frame count");'
        )
        ptrs.append(f"    {sym},")
        lens.append(f"    {item['frames']}u,")
        names.append(f'    "{item["label"]}",')

    tune = tune_steps_q16()
    arrays_text = "\n\n".join(arrays)
    return f'''/* ---------------------------------------------------------------------
 * Beta 3.8 Drum Bank + Tune.
 *
 * Eight independent one-shot PCM16 voices share the hardware audio render.
 * Q16.16 phase and linear interpolation provide -12..+12 semitone playback.
 * A pad captures the current tune when triggered; later knob moves do not
 * alter the pitch of an already-running hit.
 */
#define BB_SAMPLE_KEY 26u             /* 3.7 regression: G5 is still KICK */
#define BB_SAMPLE_FIRST_KEY {FIRST_SAMPLE_KEY}u
#define BB_SAMPLE_PAD_COUNT {SAMPLE_PAD_COUNT}u
#define BB_SAMPLE_KEY_MASK (0xFFu << BB_SAMPLE_FIRST_KEY)
#define BB_SAMPLE_EDGE_FADE 32u
#define BB_SAMPLE_RETRIGGER_FADE 64u
#define BB_SAMPLE_TUNE_ENCODER {TUNE_ENCODER}u
#define BB_SAMPLE_TUNE_MIN ({TUNE_MIN})
#define BB_SAMPLE_TUNE_MAX {TUNE_MAX}
#define BB_SAMPLE_TUNE_COUNT {TUNE_MAX - TUNE_MIN + 1}u
#define BB_SAMPLE_MIX_SHIFT 9

static const char BB_SAMPLER_ALPHA_MARKER[] __attribute__((used)) = "SAMPLER ALPHA";
static const char BB_SAMPLE_ASSET_MARKER[] __attribute__((used)) = "KICK_TIGHT PCM16";
static const char BB_SAMPLE_KEY_MARKER[] __attribute__((used)) = "TOP KEY ONE SHOT";
static const char BB_SAMPLE_MIX_MARKER[] __attribute__((used)) = "SAMPLE + SYNTH MIX";
static const char BB_SAMPLE_FADE_MARKER[] __attribute__((used)) = "SAMPLE RETRIGGER FADE";
static const char BB_SAMPLE_FORMAT_MARKER[] __attribute__((used)) = "44100 MONO PCM16";
static const char BB_DRUM_BANK_MARKER[] __attribute__((used)) = "DRUM BANK 8";
static const char BB_SAMPLE_POLY_MARKER[] __attribute__((used)) = "8 SAMPLE VOICES";
static const char BB_SAMPLE_TUNE_MARKER[] __attribute__((used)) = "K1 SAMPLE TUNE";
static const char BB_SAMPLE_INTERP_MARKER[] __attribute__((used)) = "LINEAR INTERPOLATION";
static const char BB_SAMPLE_RANGE_MARKER[] __attribute__((used)) = "C5-G5 DRUM PADS";

{arrays_text}

static const int16_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {{
{chr(10).join(ptrs)}
}};

static const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {{
{chr(10).join(lens)}
}};

static const char *const BB_SAMPLE_NAME[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {{
{chr(10).join(names)}
}};

static const uint32_t BB_SAMPLE_TUNE_STEP_Q16[BB_SAMPLE_TUNE_COUNT] = {{
{format_u32_array(tune)}
}};

typedef struct {{
    uint32_t phase_q16;
    uint32_t step_q16;
    uint32_t pending_step_q16;
    uint32_t retrigger_rem;
    uint8_t active;
    uint8_t pending;
}} bb_sample_voice_t;

static bb_sample_voice_t bb_sample_voice[BB_SAMPLE_PAD_COUNT];
static uint32_t bb_sample_prev_notes;
static volatile int8_t bb_sample_tune;

static uint32_t bb_sample_step_for_tune(void)
{{
    int32_t t = (int32_t)bb_sample_tune;
    if (t < BB_SAMPLE_TUNE_MIN) t = BB_SAMPLE_TUNE_MIN;
    if (t > BB_SAMPLE_TUNE_MAX) t = BB_SAMPLE_TUNE_MAX;
    return BB_SAMPLE_TUNE_STEP_Q16[(uint32_t)(t - BB_SAMPLE_TUNE_MIN)];
}}

static __attribute__((noinline,used)) void bb_sample_tune_steps(int32_t steps)
{{
    int32_t t = (int32_t)bb_sample_tune + steps;
    if (t < BB_SAMPLE_TUNE_MIN) t = BB_SAMPLE_TUNE_MIN;
    if (t > BB_SAMPLE_TUNE_MAX) t = BB_SAMPLE_TUNE_MAX;
    bb_sample_tune = (int8_t)t;
}}

static void bb_sample_start_now(uint32_t pad, uint32_t step_q16)
{{
    bb_sample_voice_t *v;
    if (pad >= BB_SAMPLE_PAD_COUNT) return;
    v = &bb_sample_voice[pad];
    v->phase_q16 = 0u;
    v->step_q16 = step_q16;
    v->pending_step_q16 = step_q16;
    v->retrigger_rem = 0u;
    v->pending = 0u;
    v->active = 1u;
}}

static void bb_sample_stop(void)
{{
    uint32_t pad;
    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {{
        bb_sample_voice[pad].phase_q16 = 0u;
        bb_sample_voice[pad].step_q16 = 65536u;
        bb_sample_voice[pad].pending_step_q16 = 65536u;
        bb_sample_voice[pad].retrigger_rem = 0u;
        bb_sample_voice[pad].active = 0u;
        bb_sample_voice[pad].pending = 0u;
    }}
    bb_sample_prev_notes = 0u;
}}

static __attribute__((noinline,used)) void bb_sample_trigger(uint32_t pad)
{{
    bb_sample_voice_t *v;
    uint32_t step;
    if (pad >= BB_SAMPLE_PAD_COUNT) return;
    v = &bb_sample_voice[pad];
    step = bb_sample_step_for_tune();
    if (!v->active) {{
        bb_sample_start_now(pad, step);
        return;
    }}
    v->pending_step_q16 = step;
    if (!v->pending) {{
        v->pending = 1u;
        v->retrigger_rem = BB_SAMPLE_RETRIGGER_FADE;
    }}
}}

static __attribute__((noinline,used)) void bb_sample_from_keys(uint32_t notes)
{{
    uint32_t pad;
    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {{
        uint32_t bit = 1u << (BB_SAMPLE_FIRST_KEY + pad);
        if ((notes & bit) && !(bb_sample_prev_notes & bit))
            bb_sample_trigger(pad);
    }}
    bb_sample_prev_notes = notes;
}}

static int32_t bb_sample_mix_one(int32_t synth)
{{
    uint32_t pad;
    int64_t mix = synth;

    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {{
        bb_sample_voice_t *v = &bb_sample_voice[pad];
        const int16_t *data;
        uint32_t frames, idx, frac, left;
        int32_t gain_q15 = 32767;
        int32_t s0, s1, x, sample24;
        uint8_t restart = 0u;

        if (!v->active)
            continue;

        data = BB_SAMPLE_DATA[pad];
        frames = BB_SAMPLE_LENGTH[pad];
        idx = v->phase_q16 >> 16;
        frac = v->phase_q16 & 0xFFFFu;

        if (idx + 1u >= frames) {{
            if (v->pending)
                bb_sample_start_now(pad, v->pending_step_q16);
            else {{
                v->active = 0u;
                v->phase_q16 = 0u;
            }}
            continue;
        }}

        s0 = (int32_t)data[idx];
        s1 = (int32_t)data[idx + 1u];
        x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);

        if (idx < BB_SAMPLE_EDGE_FADE)
            gain_q15 = (int32_t)(idx << 10);
        left = (frames - 1u) - idx;
        if (left < BB_SAMPLE_EDGE_FADE) {{
            int32_t g = (int32_t)(left << 10);
            if (g < gain_q15) gain_q15 = g;
        }}

        if (v->pending) {{
            uint32_t r = v->retrigger_rem;
            int32_t rg;
            if (r > BB_SAMPLE_RETRIGGER_FADE) r = BB_SAMPLE_RETRIGGER_FADE;
            rg = (int32_t)(r << 9);
            gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);
            if (v->retrigger_rem)
                v->retrigger_rem--;
            if (!v->retrigger_rem)
                restart = 1u;
        }}

        sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);
        mix += sample24;

        if (restart)
            bb_sample_start_now(pad, v->pending_step_q16);
        else
            v->phase_q16 += v->step_q16;
    }}

    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;
    if (mix < -0x04000000) mix = -0x04000000;
    return (int32_t)mix;
}}
'''

def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 3.8 {why} anchor count is {n}, expected 1")
    return src.replace(old, new, 1)

def validate_tune_table(src: str) -> None:
    m = re.search(
        r"BB_SAMPLE_TUNE_STEP_Q16\[BB_SAMPLE_TUNE_COUNT\] = \{(.*?)\n\};",
        src, re.S,
    )
    if not m:
        raise SystemExit("STOP: Beta 3.8 tune table missing")
    vals = [int(x) for x in re.findall(r"\d+", m.group(1))]
    ref = tune_steps_q16()
    if vals != ref:
        raise SystemExit("STOP: Beta 3.8 Q16 tune table differs from build reference")
    if vals[0] != 32768 or vals[12] != 65536 or vals[24] != 131072:
        raise SystemExit("STOP: Beta 3.8 octave tune sentinels failed")

def validate_bank_source(src: str, bank: list[dict]) -> None:
    required = [
        "#define BB_SAMPLE_FIRST_KEY 19u",
        "#define BB_SAMPLE_PAD_COUNT 8u",
        "#define BB_SAMPLE_KEY_MASK (0xFFu << BB_SAMPLE_FIRST_KEY)",
        "#define BB_SAMPLE_TUNE_ENCODER 2u",
        "BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]",
        "BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT]",
        "bb_sample_voice[BB_SAMPLE_PAD_COUNT]",
        "bb_sample_tune_steps",
        "v->phase_q16 += v->step_q16",
        "(s1 - s0)",
        "bb_sample_from_keys(notes);",
        "bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);",
        "bb_sample_mix_one(s);",
        '"DRUM BANK 8"',
        '"8 SAMPLE VOICES"',
        '"K1 SAMPLE TUNE"',
        '"LINEAR INTERPOLATION"',
        '"C5-G5 DRUM PADS"',
        '"TOP KEY ONE SHOT"',
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 3.8 source gates missing: {missing}")

    for item in bank:
        sym = c_symbol(item["label"])
        m = re.search(
            rf"static const int16_t {re.escape(sym)}\[\d+\] = \{{(.*?)\n\}};",
            src, re.S,
        )
        if not m:
            raise SystemExit(f"STOP: Beta 3.8 embedded array missing: {item['label']}")
        vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
        if len(vals) != item["frames"]:
            raise SystemExit(
                f"STOP: Beta 3.8 {item['label']} frame count {len(vals)} != {item['frames']}"
            )
        packed = struct.pack("<" + "h" * len(vals), *vals)
        if packed != item["pcm"]:
            raise SystemExit(f"STOP: Beta 3.8 {item['label']} embedded PCM mismatch")

    validate_tune_table(src)

def materialise_beta38():
    # First generate the exact proven 3.7-equivalent source under Beta 3.8
    # filenames. Then replace only its sampler block with the multi-voice engine.
    hashes = ALPHA_MATERIALISE()
    bank = read_bank()
    main_path = GEN / "bboy_beta38.c"
    main = main_path.read_text()

    start = main.find("/* ---------------------------------------------------------------------\n * Beta 3.8 Sampler Alpha:")
    end = main.find("\nstatic void bb_irq_quiet(void)", start)
    if start < 0 or end < 0:
        raise SystemExit("STOP: Beta 3.8 could not locate inherited Sampler Alpha block")
    main = main[:start] + bank_source(bank) + main[end:]

    # Inherited key routing already calls bb_sample_from_keys() and masks with
    # BB_SAMPLE_KEY_MASK. Our broader mask therefore reserves all top 8 keys.
    old_encoder = (
        "        {\n"
        "            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];\n"
        "            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;\n"
        "            if (preset_steps) bb_patch_select_steps(preset_steps);\n"
        "        }\n"
        "        for (e=0; e<FM1_NENC; e++)\n"
        "            if (e != BB_PRESETS_ENCODER) fm1_in.enc_steps[e]=0;"
    )
    new_encoder = (
        "        {\n"
        "            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];\n"
        "            int32_t tune_steps = fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER];\n"
        "            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;\n"
        "            fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER] = 0;\n"
        "            if (preset_steps) bb_patch_select_steps(preset_steps);\n"
        "            if (tune_steps) bb_sample_tune_steps(tune_steps);\n"
        "        }\n"
        "        for (e=0; e<FM1_NENC; e++)\n"
        "            if (e != BB_PRESETS_ENCODER && e != BB_SAMPLE_TUNE_ENCODER) fm1_in.enc_steps[e]=0;"
    )
    main = replace_once(main, old_encoder, new_encoder, "PRESETS/K1 encoder routing")

    main_path.write_text(main)

    # Re-run inherited DX bank gate plus all new sample-bank/tune gates.
    BANK["validate_bank_source"](main)
    validate_bank_source(main, bank)

    hashes["bboy_beta38.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    for item in bank:
        key = re.sub(r"[^a-z0-9]+", "_", item["label"].lower())
        hashes[f"sample_{key}_raw_sha256"] = item["raw_sha256"]
        hashes[f"sample_{key}_source_pcm_sha256"] = item["source_pcm_sha256"]
        hashes[f"sample_{key}_pcm_sha256"] = item["pcm_sha256"]
    return hashes

# The inherited 3.5->3.8 build_app calls materialise_beta38() by name.
SEED["materialise_beta38"] = materialise_beta38

def write_report(pkgmeta: dict, buildmeta: dict, bank: list[dict], output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 3.8 - DRUM BANK + TUNE - BUILD REPORT",
        "============================================================",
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
        f"Dexed/msfa ref:  {ALPHA['BANK']['SEED']['DEXED_REF']}",
        "",
        "GENERATED SOURCE",
        "----------------",
        f"bboy_beta38.c SHA256:            {sh['bboy_beta38.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Source snapshot directory: hardware/ac791n/build/beta38_src/",
        "",
        "DRUM BANK ASSETS (C5 -> G5)",
        "---------------------------",
    ]
    key_names = ["C5", "C#5", "D5", "D#5", "E5", "F5", "F#5", "G5"]
    for key_name, item in zip(key_names, bank):
        lines += [
            f"{key_name:3s}  {item['label']:7s}  {item['frames']:6d} frames  "
            f"{item['duration_ms']:8.3f} ms  src {item['source_channels']}ch  blob {item['blob_sha1']}",
            f"     Embedded mono PCM SHA256 {item['pcm_sha256']}",
        ]

    lines += [
        "",
        "BETA 3.8 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven Beta 3.7 / FM-1_870 Sampler Alpha baseline retained",
        "PASS - complete hardware-proven Beta 3.6 five-voice DX bank retained",
        "PASS - signed release-ramp and clean mono handoff fixes retained",
        "PASS - PRESETS encoder remains DX A..E selector",
        "PASS - top eight physical keys C5..G5 reserved for drum bank",
        "PASS - G5 remains KICK_TIGHT as Beta 3.7 hardware regression",
        "PASS - eight independent one-shot sample voices implemented",
        "PASS - each repository WAV validated by frozen Git blob identity",
        "PASS - every WAV validated as 44.1 kHz signed PCM16, mono or stereo",
        "PASS - stereo source assets are deterministically downmixed L/R -> mono at build time",
        "PASS - exact generated mono PCM payload of every bank asset embedded in linked application image",
        "PASS - K1 / physical encoder 2 controls global sample tune -12..+12 semitones",
        "PASS - tune is captured per hit; running voices keep their trigger pitch",
        "PASS - 25-entry Q16.16 semitone table verified (-12 = 0.5x, 0 = 1x, +12 = 2x)",
        "PASS - linear interpolation used between source PCM frames",
        "PASS - per-pad 64-output-frame retrigger fade retained",
        "PASS - 32-source-frame sample-edge fades retained",
        "PASS - sample bank mixed with DX synth before MASTER",
        "PASS - lower 19 note keys remain available to DX synth",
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
        "1. Updater identity should be FM-1_880.",
        "2. G5 should still be the familiar KICK_TIGHT from Beta 3.7.",
        "3. Descending from G5: SNARE, CLAP, CHH, OHH, CONGA, SHAKER, RIM.",
        "4. Multiple different drum keys should overlap/sound simultaneously.",
        "5. Repeated hits on the same pad should retrigger cleanly without a large click.",
        "6. K1 clockwise raises the pitch of NEW drum hits one semitone per detent, max +12.",
        "7. K1 counter-clockwise lowers NEW drum hits, min -12.",
        "8. Twelve K1 clicks from centre should make a new drum hit approximately one octave higher/lower.",
        "9. A drum already ringing should not bend when K1 moves; the next hit uses the new tune.",
        "10. Lower 19 keys should still play the current PRESETS-selected DX voice.",
        "11. Hold a DX note and play several drums: synth and drums should coexist.",
        "12. MASTER should scale both systems; synth click fixes should remain intact.",
        "",
        "NOT IN 3.8",
        "----------",
        "No user sample upload, waveform trim, chop map, gated/loop playback, recording,",
        "layers A/B/C, sample UI, sequencer or per-pad tune/level controls yet.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been independently reviewed.",
        "",
    ]
    (BUILD / "Beta38_Build_Report.txt").write_text("\n".join(lines))

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()

    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    bank = read_bank()

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    # Inherited proven compiler/link/layout/resource gates, pointed at our
    # multi-voice materialiser.
    app_image, buildmeta = SEED["build_app"]()

    src = (GEN / "bboy_beta38.c").read_text()
    BANK["validate_bank_source"](src)
    validate_bank_source(src, bank)

    # Re-run linked-image gates from both 3.6 and 3.7, then add 3.8 markers.
    inherited_markers = [
        b"PATCH BANK 5", b"PRESETS PATCH SELECT", b"FIXED 316HZ",
        b"ALG5 MULTISTACK", b"REF F50D14", b"FM STACK  ", b"FEEDBACK  ",
        b"FIXED316  ", b"MULTI ALG5", b"SAMPLER ALPHA", b"KICK_TIGHT PCM16",
        b"TOP KEY ONE SHOT", b"SAMPLE + SYNTH MIX", b"SAMPLE RETRIGGER FADE",
        b"44100 MONO PCM16",
    ]
    new_markers = [
        b"DRUM BANK 8", b"8 SAMPLE VOICES", b"K1 SAMPLE TUNE",
        b"LINEAR INTERPOLATION", b"C5-G5 DRUM PADS",
    ]
    missing = [m.decode("ascii") for m in inherited_markers + new_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 3.8 linked markers missing: {missing}")

    # Every exact PCM payload must survive contiguously in the final app image.
    for item in bank:
        if item["pcm"] not in app_image:
            raise SystemExit(f"STOP: Beta 3.8 exact {item['label']} PCM payload missing from linked app")

    elf = BUILD / "bboy_beta38.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    for sym in (
        "bb_patch_select_steps",
        "bb_sample_trigger",
        "bb_sample_from_keys",
        "bb_sample_tune_steps",
    ):
        if not re.search(r"\b" + re.escape(sym) + r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 3.8 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta38.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta38_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 3.8 candidate")

    write_report(pkgmeta, buildmeta, bank, output, stock)
    print(f"Beta 3.8 source:   {GEN}")
    print(f"Beta 3.8 app:      {BUILD / 'bboy_beta38.bin'}")
    print(f"Beta 3.8 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta38_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta38_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta38 build report + Beta38 preflight report for review.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
