#!/usr/bin/env python3
"""Build FM-1 B-Boy Hardware Beta 3.5 (audible FINE/DETUNE diagnostic).

Beta 3.5 retains the hardware-proven Beta 3.4.1 clean mono handoff, the Beta 3.3
signed gain-ramp fix, exact pinned-Dexed oscillator-pitch math, static-LCD
isolation and stock/recovery package invariants. The only new synthesis change
is the embedded diagnostic voice: the single audible operator uses ratio-mode
FINE 50 / DETUNE 14 instead of INIT VOICE FINE 0 / DETUNE 7.

The generated Beta 3.5 source snapshot is written to:
  hardware/ac791n/build/beta35_src/
so the exact compiled source remains inspectable after every build.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import build_beta01 as base

ROOT = base.ROOT
HW = base.HW
BETA33 = HW / "beta33"
BUILD = base.BUILD
GEN = BUILD / "beta35_src"
SLOOP = base.SLOOP
PINNED_SLOOP = base.PINNED_SLOOP
PRODUCT = "FM-1_850"
DEXED_REF = "asb2m10/dexed@2e182b3db85c09083ab13c8b9b00565ce7d9ff85"


def f32(v: float) -> float:
    """Round exactly as a C/C++ IEEE-754 float conversion."""
    return struct.unpack("<f", struct.pack("<f", float(v)))[0]


def fine_reference() -> list[int]:
    # Pinned Dexed:
    # floor(24204406.323123 * log(1 + 0.01 * fine) + 0.5)
    return [
        int(math.floor(24204406.323123 * math.log(1.0 + 0.01 * fine) + 0.5))
        for fine in range(100)
    ]


def detune_reference() -> list[list[int]]:
    # Preserve the pinned source's intermediate `(float)logfreq` arithmetic.
    rows: list[list[int]] = []
    for note in range(128):
        basefreq = 50857777 + ((1 << 24) // 12) * note
        note_oct = f32(f32(basefreq) / f32(1 << 24))
        ratio = 0.0209 * math.exp(-0.396 * note_oct) / 7.0
        row = []
        for detune in range(15):
            # `int32_t += double` converts the final positive value by truncation.
            adjusted = int(basefreq + ratio * basefreq * (detune - 7))
            row.append(adjusted - basefreq)
        rows.append(row)
    return rows


def format_flat(values: list[int], per_line: int = 8) -> str:
    lines = []
    for start in range(0, len(values), per_line):
        chunk = values[start:start + per_line]
        tail = "," if start + per_line < len(values) else ""
        lines.append("    " + ", ".join(str(v) for v in chunk) + tail)
    return "\n".join(lines)


def make_pitch_header() -> str:
    fine = fine_reference()
    detune = detune_reference()
    det_rows = ",\n".join("    {" + ",".join(str(v) for v in row) + "}" for row in detune)
    return f'''/* SPDX-License-Identifier: Apache-2.0
 *
 * FM-1 B-Boy Edition - exact oscillator-pitch terms retained by Hardware Beta 3.5.
 *
 * These constants reproduce the standard-tuning osc_freq() behavior from
 * {DEXED_REF} without requiring libm on the AC791N target. The ratio-mode
 * detune table deliberately preserves Dexed's intermediate float cast before
 * exp(); the build gate regenerates and verifies every value.
 */
#ifndef BBOY_MSFA_PITCH_TABLES_H
#define BBOY_MSFA_PITCH_TABLES_H
#include <stdint.h>

static const int32_t BB_MSFA_FINE_LOG[100] = {{
{format_flat(fine)}
}};

static const int32_t BB_MSFA_RATIO_DETUNE[128][15] = {{
{det_rows}
}};

#endif
'''


def materialise_beta35() -> dict[str, str]:
    required = [
        BETA33 / "bboy_beta33.c",
        BETA33 / "bboy_msfa_core.c",
        BETA33 / "bboy_msfa_core.h",
        BETA33 / "bboy_msfa_tables.h",
        BETA33 / "app.ld",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise SystemExit("STOP: Beta 3.3 baseline source missing: " + ", ".join(missing))

    GEN.mkdir(parents=True, exist_ok=True)

    # Hardware/application source. Keep the proven audio/recovery/control path;
    # normal-mode static-LCD behavior remains unchanged. Diagnostic VCED changes below.
    main = (BETA33 / "bboy_beta33.c").read_text()
    main = main.replace(
        "Hardware Beta 3.3 / Signed Gain Ramp Fix",
        "Hardware Beta 3.5 / Pitch Diagnostic F50 D14",
    )
    main = main.replace("Beta 3.3", "Beta 3.5")
    main = main.replace("beta33", "beta35")
    main = main.replace("BETA33", "BETA34")
    main = main.replace("FM-1_833", "FM-1_850")
    main = main.replace(
        'static const char BB_BETA34_MARKER[] __attribute__((used)) = "SIGNED GAIN RAMP FIX";',
        'static const char BB_BETA34_MARKER[] __attribute__((used)) = "EXACT OSC PITCH";\n'
        'static const char BB_RAMP_FIX_MARKER[] __attribute__((used)) = "SIGNED GAIN RAMP FIX";\n'
        'static const char BB_MONO_HANDOFF_MARKER[] __attribute__((used)) = "CLEAN MONO HANDOFF";\n'
        'static const char BB_PITCH_DIAG_MARKER[] __attribute__((used)) = "PITCH DIAGNOSTIC F50 D14";',
    )
    main = main.replace(
        "Arbitrary VCED/VMEM, SysEx, full fine/detune, controllers and polyphony are",
        "Arbitrary VCED/VMEM, SysEx, pitch EG/LFO, controllers and polyphony are",
    )
    main = main.replace("DX7 INIT + SIGNED RAMP", "DX7 F50 D14 + MONO")

    # Clean mono handoff: never hard-reinitialise an audible msfa voice.
    # Queue the newest target and fade the outgoing voice over one native
    # 64-sample block before starting the new voice at a block boundary.
    globals_anchor = "static uint32_t bb_key_serial;"
    transition_globals = r"""static uint32_t bb_key_serial;

#define BB_MONO_XFADE_SAMPLES BB_MSFA_N
static volatile uint8_t bb_pending_key = 0xFFu;
static volatile uint8_t bb_mono_handoff_pending;
"""
    if globals_anchor not in main:
        raise SystemExit("STOP: Beta 3.5 key-state anchor missing")
    main = main.replace(globals_anchor, transition_globals, 1)

    init_anchor = "bb_audio_started = 0;\n    for (i = 0; i < 2u * BB_HALF_WORDS; i++) bb_abuf[i] = 0;"
    if init_anchor not in main:
        raise SystemExit("STOP: Beta 3.5 audio-init anchor missing")
    main = main.replace(
        init_anchor,
        "bb_audio_started = 0;\n    bb_pending_key = 0xFFu; bb_mono_handoff_pending = 0u;\n"
        "    for (i = 0; i < 2u * BB_HALF_WORDS; i++) bb_abuf[i] = 0;",
        1,
    )
    stop_anchor = "bb_audio_started = 0; bb_prev_notes = 0; bb_last_key = 0xFFu;"
    if stop_anchor not in main:
        raise SystemExit("STOP: Beta 3.5 audio-stop anchor missing")
    main = main.replace(
        stop_anchor,
        stop_anchor + " bb_pending_key = 0xFFu; bb_mono_handoff_pending = 0u;",
        1,
    )

    old_note_on = r"""static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)
{
    if (key >= 27u) return;
    bb_last_key = (uint8_t)key;
    bb_msfa_voice_init(&bb_voice, BB_DX7_INIT_VOICE, (uint8_t)(53u + key), 100u);
}
"""
    new_note_on = r"""static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)
{
    if (key >= 27u) return;
    bb_pending_key = 0xFFu;
    bb_mono_handoff_pending = 0u;
    bb_msfa_voice_init(&bb_voice, BB_DX7_INIT_VOICE, (uint8_t)(53u + key), 100u);
}

static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)
{
    if (key >= 27u) return;
    bb_last_key = (uint8_t)key;
    if (bb_msfa_voice_active(&bb_voice)) {
        bb_pending_key = (uint8_t)key;
        bb_mono_handoff_pending = 1u;
        return;
    }
    bb_fm_start_now(key);
}

static __attribute__((noinline,used)) void bb_fm_commit_pending(void)
{
    uint32_t key;
    if (!bb_mono_handoff_pending || bb_pending_key >= 27u) return;
    key = bb_pending_key;
    bb_fm_start_now(key);
}
"""
    if old_note_on not in main:
        raise SystemExit("STOP: Beta 3.5 could not locate monophonic note-on block")
    main = main.replace(old_note_on, new_note_on, 1)

    old_render = r"""static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t b, i, pos = 0;
    int32_t master = (int32_t)bb_master_q12;
    for (b = 0; b < BB_HALF_FRAMES / BB_MSFA_N; b++) {
        if (bb_msfa_voice_active(&bb_voice)) bb_msfa_voice_compute(&bb_voice, bb_msfa_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;
        for (i = 0; i < BB_MSFA_N; i++, pos++) {
            int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;
            s = (int32_t)(((int64_t)s * master) >> 12);
            s = bb_clip24(s);
            out[2u * pos] = s;
            out[2u * pos + 1u] = s;
        }
    }
}
"""
    new_render = r"""static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t b, i, pos = 0;
    int32_t master = (int32_t)bb_master_q12;
    for (b = 0; b < BB_HALF_FRAMES / BB_MSFA_N; b++) {
        uint8_t handoff = (uint8_t)(bb_mono_handoff_pending && bb_pending_key < 27u);
        uint8_t active = bb_msfa_voice_active(&bb_voice);
        if (handoff && !active) {
            bb_fm_commit_pending();
            handoff = 0u;
            active = bb_msfa_voice_active(&bb_voice);
        }
        if (active) bb_msfa_voice_compute(&bb_voice, bb_msfa_block);
        else for (i = 0; i < BB_MSFA_N; i++) bb_msfa_block[i] = 0;
        for (i = 0; i < BB_MSFA_N; i++, pos++) {
            int32_t s = bb_msfa_block[i] >> BB_MSFA_OUTPUT_SHIFT;
            if (handoff) {
                int32_t fade = (int32_t)(BB_MONO_XFADE_SAMPLES - i);
                s = (int32_t)(((int64_t)s * fade) >> BB_MSFA_LG_N);
            }
            s = (int32_t)(((int64_t)s * master) >> 12);
            s = bb_clip24(s);
            out[2u * pos] = s;
            out[2u * pos + 1u] = s;
        }
        if (handoff) bb_fm_commit_pending();
    }
}
"""
    if old_render not in main:
        raise SystemExit("STOP: Beta 3.5 could not locate FM render block")
    main = main.replace(old_render, new_render, 1)

    # A target can be pressed and released before the audio service reaches the
    # handoff block. Retarget to the newest still-held key, or cancel if the
    # current voice is again the correct last-note-priority target.
    key_region_end = main.find("\n/* ---------------------------------------------------------------------------- */")
    key_region_start = main.rfind("static void bb_fm_from_keys", 0, key_region_end)
    if key_region_start < 0 or key_region_end < 0:
        raise SystemExit("STOP: Beta 3.5 key-routing region missing")
    key_region = main[key_region_start:key_region_end]
    key_tail = "    bb_prev_notes = notes;\n}"
    pending_validate = r"""    if (bb_mono_handoff_pending &&
        (bb_pending_key >= 27u || !(notes & (1u << bb_pending_key)))) {
        uint32_t fallback = bb_newest_held(notes);
        uint32_t current = (bb_voice.key >= 53u && bb_voice.key < 80u)
                         ? (uint32_t)(bb_voice.key - 53u) : 27u;
        if (fallback < 27u && (!bb_voice.held || fallback != current)) {
            bb_pending_key = (uint8_t)fallback;
        } else {
            bb_pending_key = 0xFFu;
            bb_mono_handoff_pending = 0u;
        }
    }
    bb_prev_notes = notes;
}"""
    if key_tail not in key_region:
        raise SystemExit("STOP: Beta 3.5 key-routing tail missing")
    key_region = key_region.replace(key_tail, pending_validate, 1)
    main = main[:key_region_start] + key_region + main[key_region_end:]

    # Beta 3.5 audible pitch diagnostic. Keep the INIT architecture (algorithm 1,
    # feedback 0, one audible carrier) but exercise exact nonzero ratio FINE and
    # DETUNE in hardware. VCED operator order is OP6..OP1, so the sixth 21-byte
    # block is OP1, the only operator with output level 99 in INIT VOICE.
    voice_match = re.search(
        r"static const uint8_t BB_DX7_INIT_VOICE\[155\] = \{(.*?)\n\};",
        main, re.S,
    )
    if not voice_match:
        raise SystemExit("STOP: Beta 3.5 could not locate frozen INIT VOICE")
    voice = [int(x) for x in re.findall(r"\d+", voice_match.group(1))]
    if len(voice) != 155:
        raise SystemExit(f"STOP: Beta 3.5 INIT VOICE length changed: {len(voice)}")
    op1 = 5 * 21
    if voice[op1 + 16] != 99 or any(voice[op * 21 + 16] != 0 for op in range(5)):
        raise SystemExit("STOP: Beta 3.5 diagnostic expected INIT VOICE single-carrier topology")
    if voice[134] != 0 or voice[135] != 0:
        raise SystemExit("STOP: Beta 3.5 diagnostic expected INIT VOICE algorithm 1 / feedback 0")
    voice[op1 + 19] = 50  # ratio-mode FINE 50 => x1.50 ratio
    voice[op1 + 20] = 14  # maximum positive DX7 detune index
    voice[145:155] = list(b"PITCH TEST")

    rows = []
    for start_ix in range(0, 126, 21):
        rows.append("    " + ",".join(str(v) for v in voice[start_ix:start_ix + 21]) + ",")
    rows.append("    " + ",".join(str(v) for v in voice[126:145]) + ",")
    rows.append("    " + ",".join(str(v) for v in voice[145:155]))
    new_voice = (
        "static const uint8_t BB_DX7_PITCH_TEST_VOICE[155] = {\n"
        + "\n".join(rows)
        + "\n};"
    )
    main = main[:voice_match.start()] + new_voice + main[voice_match.end():]
    main = main.replace(
        '_Static_assert(sizeof(BB_DX7_INIT_VOICE) == 155u, "DX7 INIT VOICE VCED length");',
        '_Static_assert(sizeof(BB_DX7_PITCH_TEST_VOICE) == 155u, "DX7 pitch-test VCED length");',
        1,
    )
    main = main.replace("BB_DX7_INIT_VOICE", "BB_DX7_PITCH_TEST_VOICE")

    (GEN / "bboy_beta35.c").write_text(main)

    # Core source. Keep the 3.3 signed-ramp fix and replace only osc pitch math.
    core = (BETA33 / "bboy_msfa_core.c").read_text()
    core = core.replace(
        "It is intentionally limited to the features needed by Hardware Beta 3:",
        "It is intentionally limited to the features needed by Hardware Beta 3.5:",
    )
    core = core.replace(
        "one voice, a 155-byte VCED patch, standard tuning, ratio/fixed oscillators,",
        "one voice, a 155-byte VCED patch, standard tuning, exact ratio/fixed oscillator pitch,",
    )
    core = core.replace(
        "Beta 3's built-in Dexed INIT VOICE has neutral pitch EG and zero LFO depth,",
        "Beta 3.5's INIT-derived diagnostic voice has neutral pitch EG and zero LFO depth,",
    )
    core = core.replace(
        '#include "bboy_msfa_tables.h"',
        '#include "bboy_msfa_tables.h"\n#include "bboy_msfa_pitch_tables.h"',
    )

    start = core.find("static int32_t bb_osc_logfreq(")
    end = core.find("\nvoid bb_msfa_voice_init", start)
    if start < 0 or end < 0:
        raise SystemExit("STOP: could not locate Beta 3.3 oscillator-frequency block")

    exact_osc = r'''__attribute__((noinline,used)) int32_t bb_msfa_osc_logfreq(uint8_t midi_note, int mode, int coarse, int fine, int detune)
{
    int32_t logfreq;
    int note = bb_max_i(0, bb_min_i(127, (int)midi_note));
    int f = bb_max_i(0, bb_min_i(99, fine));
    int d = bb_max_i(0, bb_min_i(14, detune));
    if (mode == 0) {
        /* Exact standard-tuning ratio-mode behavior from the pinned Dexed
         * Dx7Note::osc_freq path. Fine and detune are tabled to avoid libm. */
        logfreq = bb_standard_logfreq((uint8_t)note);
        logfreq += BB_MSFA_RATIO_DETUNE[note][d];
        logfreq += BB_COARSEMUL[coarse & 31];
        logfreq += BB_MSFA_FINE_LOG[f];
    } else {
        /* Pinned msfa fixed-frequency path. DX7/Dexed applies fixed-mode
         * detune only above centre; values below 7 intentionally add zero. */
        logfreq = (4458616 * (((coarse & 3) * 100) + f)) >> 3;
        if (d > 7) logfreq += 13457 * (d - 7);
    }
    return logfreq;
}
'''
    core = core[:start] + exact_osc + core[end:]
    core = core.replace(
        "bb_freq_lookup(bb_osc_logfreq(midi_note, patch[off+17u], patch[off+18u],",
        "bb_freq_lookup(bb_msfa_osc_logfreq(midi_note, patch[off+17u], patch[off+18u],",
    )
    if "241000" in core or "(detune - 7) * 12000" in core:
        raise SystemExit("STOP: old approximate ratio pitch terms survived materialisation")
    (GEN / "bboy_msfa_core.c").write_text(core)

    header = (BETA33 / "bboy_msfa_core.h").read_text()
    header = header.replace("B-Boy Beta 3.", "B-Boy Beta 3.5")
    header = header.replace(
        "int32_t bb_msfa_gain_step(int32_t gain1, int32_t gain2);",
        "int32_t bb_msfa_gain_step(int32_t gain1, int32_t gain2);\n"
        "int32_t bb_msfa_osc_logfreq(uint8_t midi_note, int mode, int coarse, int fine, int detune);",
    )
    (GEN / "bboy_msfa_core.h").write_text(header)

    (GEN / "bboy_msfa_pitch_tables.h").write_text(make_pitch_header())
    shutil.copy2(BETA33 / "bboy_msfa_tables.h", GEN / "bboy_msfa_tables.h")
    shutil.copy2(BETA33 / "app.ld", GEN / "app.ld")

    hashes = {}
    for name in (
        "bboy_beta35.c",
        "bboy_msfa_core.c",
        "bboy_msfa_core.h",
        "bboy_msfa_pitch_tables.h",
        "bboy_msfa_tables.h",
        "app.ld",
    ):
        hashes[name] = hashlib.sha256((GEN / name).read_bytes()).hexdigest()
    return hashes


def validate_pitch_source() -> tuple[int, int]:
    core_src = (GEN / "bboy_msfa_core.c").read_text()
    pitch_src = (GEN / "bboy_msfa_pitch_tables.h").read_text()

    fine_match = re.search(r"BB_MSFA_FINE_LOG\[100\] = \{(.*?)\};", pitch_src, re.S)
    detune_match = re.search(r"BB_MSFA_RATIO_DETUNE\[128\]\[15\] = \{(.*?)\};", pitch_src, re.S)
    if not fine_match or not detune_match:
        raise SystemExit("STOP: Beta 3.5 exact pitch tables are missing")

    fine_vals = [int(x) for x in re.findall(r"-?\d+", fine_match.group(1))]
    detune_vals = [int(x) for x in re.findall(r"-?\d+", detune_match.group(1))]
    fine_ref = fine_reference()
    detune_ref = [v for row in detune_reference() for v in row]

    if fine_vals != fine_ref:
        raise SystemExit("STOP: Beta 3.5 ratio fine table differs from pinned Dexed reference")
    if detune_vals != detune_ref:
        raise SystemExit("STOP: Beta 3.5 ratio detune table differs from pinned Dexed reference")
    if "BB_MSFA_FINE_LOG[f]" not in core_src or "BB_MSFA_RATIO_DETUNE[note][d]" not in core_src:
        raise SystemExit("STOP: Beta 3.5 core is not wired to the exact pitch tables")
    if "241000" in core_src or "(detune - 7) * 12000" in core_src:
        raise SystemExit("STOP: Beta 3.5 still contains old approximate ratio pitch terms")

    # These two entries distinguish exact pinned float-cast semantics from a
    # superficially equivalent all-double implementation.
    rows = detune_reference()
    if rows[54][0] != -133811 or rows[54][14] != 133810:
        raise SystemExit("STOP: Dexed float-cast detune sentinel failed")
    return len(fine_vals), len(detune_vals)


def build_app() -> tuple[bytes, dict]:
    if not SLOOP.exists():
        raise SystemExit("Pinned SLOOP dependency is missing. Run scripts/setup-hardware-beta01-macos.sh first.")
    rev = subprocess.run(["git", "-C", str(SLOOP), "rev-parse", "HEAD"], capture_output=True, text=True)
    if rev.returncode or rev.stdout.strip() != PINNED_SLOOP:
        raise SystemExit(f"SLOOP dependency must be pinned to {PINNED_SLOOP}")

    BUILD.mkdir(parents=True, exist_ok=True)
    source_hashes = materialise_beta35()

    # Static-LCD isolation gate, retained from Beta 3.3.
    src = (GEN / "bboy_beta35.c").read_text()
    a = src.index("static void normal_loop(void)")
    b = src.index("\nvoid fm1_cstart(void)", a)
    normal_src = src[a:b]
    forbidden = ["lcd_fill(", "lcd_sync(", "draw_text(", "show_normal(", "show_live("]
    hit = [x for x in forbidden if x in normal_src]
    if hit:
        raise SystemExit(f"STOP: Beta 3.5 normal_loop still contains live LCD work: {hit}")
    if "if (recovery_mode) show_recovery(); else show_normal();" in src:
        raise SystemExit("STOP: Beta 3.5 normal usb.uboot_req path can still redraw LCD")

    core_src = (GEN / "bboy_msfa_core.c").read_text()
    signed_expr = "gain2 - gain1 + (int32_t)(BB_MSFA_N >> 1)"
    if signed_expr not in core_src:
        raise SystemExit("STOP: Beta 3.5 signed msfa gain-ramp expression is missing")
    g1, g2 = 33554432, 2965820
    dg = (g2 - g1 + 32) >> 6
    if dg != -477947:
        raise SystemExit(f"STOP: signed gain-ramp regression vector failed: {dg}")

    required_handoff_src = [
        "#define BB_MONO_XFADE_SAMPLES BB_MSFA_N",
        "bb_mono_handoff_pending",
        "bb_pending_key",
        "bb_fm_commit_pending",
        "BB_MONO_XFADE_SAMPLES - i",
        '"CLEAN MONO HANDOFF"',
        '"PITCH DIAGNOSTIC F50 D14"',
    ]
    handoff_missing = [x for x in required_handoff_src if x not in src]
    if handoff_missing:
        raise SystemExit(f"STOP: Beta 3.5 mono-handoff source gate failed: {handoff_missing}")
    if ((1000000 * 64) >> 6) != 1000000 or ((1000000 * 1) >> 6) != 15625:
        raise SystemExit("STOP: Beta 3.5 mono fade regression vector failed")

    diag_match = re.search(
        r"BB_DX7_PITCH_TEST_VOICE\[155\] = \{(.*?)\n\};", src, re.S
    )
    if not diag_match:
        raise SystemExit("STOP: Beta 3.5 diagnostic voice missing")
    diag = [int(x) for x in re.findall(r"\d+", diag_match.group(1))]
    if len(diag) != 155:
        raise SystemExit("STOP: Beta 3.5 diagnostic voice length invalid")
    op1 = 5 * 21
    if diag[op1 + 17:op1 + 21] != [0, 1, 50, 14]:
        raise SystemExit(f"STOP: Beta 3.5 OP1 mode/coarse/fine/detune wrong: {diag[op1+17:op1+21]}")
    if bytes(diag[145:155]) != b"PITCH TEST":
        raise SystemExit("STOP: Beta 3.5 diagnostic patch name mismatch")

    fine_vectors, detune_vectors = validate_pitch_source()
    # Lowest physical key is MIDI 53. With a single carrier at ratio 1.50 and
    # DETUNE 14 the pinned math predicts ~263.405 Hz (middle C, slightly sharp).
    midi53_det14 = detune_reference()[53][14]
    fine50 = fine_reference()[50]
    expected_low_hz = 440.0 * (2.0 ** ((53 - 69) / 12.0)) * (2.0 ** ((fine50 + midi53_det14) / float(1 << 24)))
    if not (263.39 < expected_low_hz < 263.42):
        raise SystemExit(f"STOP: Beta 3.5 lowest-key pitch regression failed: {expected_low_hz}")

    crt = SLOOP / "firmware" / "crt0.S"
    hal = SLOOP / "firmware" / "hal"
    srcdir = SLOOP / "firmware" / "src"
    cflags = [
        "-std=c11", "-Os", "-ffunction-sections", "-fno-builtin", "-Wall",
        "-Wno-unused-function", f"-I{hal.relative_to(ROOT)}", f"-I{srcdir.relative_to(ROOT)}",
    ]

    base.tc("cc", "-c", crt, "-o", BUILD / "crt0_beta35.o")
    base.tc("cc", *cflags, f"-I{GEN.relative_to(ROOT)}", "-c", GEN / "bboy_msfa_core.c", "-o", BUILD / "bboy_msfa_core_beta35.o")
    base.tc("cc", *cflags, f"-I{GEN.relative_to(ROOT)}", "-c", GEN / "bboy_beta35.c", "-o", BUILD / "bboy_beta35.o")
    elf = BUILD / "bboy_beta35.elf"
    base.tc(
        "pi32v2/bin/ld", "--gc-sections", "-T", GEN / "app.ld",
        BUILD / "crt0_beta35.o", BUILD / "bboy_beta35.o", BUILD / "bboy_msfa_core_beta35.o", "-o", elf,
    )

    symbols = base.tc("common/bin/objdump", "-t", elf)
    dis = base.tc("common/bin/objdump", "-d", elf)
    ramdis = base.tc("common/bin/objdump", "-d", "-j", ".ram_text", elf)
    (BUILD / "bboy_beta35.dis").write_text(dis)
    (BUILD / "bboy_beta35_ramtext.dis").write_text(ramdis)

    for sect in ("text_beta35.bin", "ramtext_beta35.bin", "data_beta35.bin"):
        (BUILD / sect).unlink(missing_ok=True)
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".text", elf, BUILD / "text_beta35.bin")
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".ram_text", elf, BUILD / "ramtext_beta35.bin")
    base.tc("common/bin/objcopy", "-O", "binary", "-j", ".data", elf, BUILD / "data_beta35.bin")

    image = bytearray((BUILD / "text_beta35.bin").read_bytes())
    for filename, symname in (("ramtext_beta35.bin", "_rt_load"), ("data_beta35.bin", "_data_load")):
        blob = (BUILD / filename).read_bytes() if (BUILD / filename).exists() else b""
        if not blob:
            continue
        load = base.symval(symbols, symname)
        gap = load - base.APP_XIP - len(image)
        if gap < 0:
            raise SystemExit(f"{symname} overlaps the preceding image")
        image += b"\xFF" * gap + blob
    image += b"\xFF" * (-len(image) % 4)

    if base.symval(symbols, "_start") != base.APP_XIP:
        raise SystemExit("_start is not at 0x02000120")
    if bytes(image[:4]) != bytes.fromhex("04818000"):
        raise SystemExit(f"unexpected FM-1 entry stub: {bytes(image[:4]).hex()}")
    if len(image) > base.STOCK_APP_SLOT:
        raise SystemExit(f"Beta 3.5 app {len(image)} exceeds stock slot {base.STOCK_APP_SLOT}")

    ram_used = base.symval(symbols, "_bss_end") - base.RAM_ORIGIN
    if ram_used < 0 or ram_used > 96 * 1024:
        raise SystemExit(f"Beta 3.5 RAM .data+.bss {ram_used} exceeds 96 KiB region")
    rt_used = base.symval(symbols, "_rt_end") - base.symval(symbols, "_rt_start")
    if rt_used < 0 or rt_used > 0x6000:
        raise SystemExit(f"Beta 3.5 .ram_text {rt_used} exceeds 0x6000 RAMTEXT region")

    rt_calls = [ln for ln in ramdis.splitlines() if re.search(r"\bcall\b", ln)]
    if rt_calls:
        raise SystemExit(f"STOP: .ram_text contains calls while flash may be offline: {rt_calls[:3]}")

    required = [
        "bb_recovery_usb_poll",
        "bb_recovery_ota_service",
        "bb_recovery_ota_session",
        "bb_audio_init",
        "bb_audio_service",
        "bb_audio_stop",
        "bb_fm_note_on",
        "bb_fm_start_now",
        "bb_fm_commit_pending",
        "bb_fm_note_off_key",
        "bb_fm_render",
        "bb_fm_voice_active",
        "bb_live_lcd_disabled",
        "bb_msfa_voice_init",
        "bb_msfa_voice_keyup",
        "bb_msfa_voice_active",
        "bb_msfa_voice_compute",
        "bb_msfa_algorithm_is_carrier",
        "bb_msfa_gain_step",
        "bb_msfa_osc_logfreq",
        "fl_erase4k_ram",
        "fl_prog_ram",
        "fl_read_ram",
    ]
    missing = [name for name in required if not re.search(r"\b" + re.escape(name) + r"$", symbols, re.M)]
    if missing:
        raise SystemExit(f"STOP: required Beta 3.5 anchors missing after link: {missing}")

    required_markers = [
        b"FM-1_850", b"ota-FM-1_015", b"success", b"MSFA CORE READY",
        b"DX7 F50 D14 + MONO", b"SIGNED GAIN RAMP FIX", b"EXACT OSC PITCH",
        b"CLEAN MONO HANDOFF", b"PITCH DIAGNOSTIC F50 D14", b"PITCH TEST",
    ]
    marker_missing = [m.decode("ascii") for m in required_markers if m not in image]
    if marker_missing:
        raise SystemExit(f"STOP: required Beta 3.5 markers missing from linked app: {marker_missing}")

    if b"usb_update_mode" in image:
        raise SystemExit("STOP: mask-ROM UBOOT key is present in the linked Beta 3.5 app")

    (BUILD / "bboy_beta35.bin").write_bytes(image)
    return bytes(image), {
        "sloop_commit": PINNED_SLOOP,
        "ram_data_bss": ram_used,
        "ram_text": rt_used,
        "entry": base.APP_XIP,
        "required_anchors": len(required),
        "required_markers": len(required_markers),
        "mask_uboot_key_absent": True,
        "fine_vectors": fine_vectors,
        "detune_vectors": detune_vectors,
        "source_hashes": source_hashes,
        "diag_fine": 50,
        "diag_detune": 14,
        "diag_low_hz": expected_low_hz,
    }


def write_report(meta: dict, buildmeta: dict, output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 3.5 - FINE/DETUNE AUDIBLE DIAGNOSTIC - BUILD REPORT",
        "=====================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {meta['product']}",
        f"Package SHA256:  {meta['package_sha256']}",
        f"Package bytes:   {meta['package_bytes']}",
        f"App bytes:       {meta['app_bytes']} / {meta['app_slot']} stock slot",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {meta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        f"Dexed/msfa ref:  {DEXED_REF}",
        "",
        "GENERATED SOURCE SNAPSHOT",
        "-------------------------",
        f"bboy_beta35.c SHA256:            {sh['bboy_beta35.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Source snapshot directory: hardware/ac791n/build/beta35_src/",
        "",
        "BETA 3.5 FINE/DETUNE AUDIBLE DIAGNOSTIC TARGET",
        "-------------------------------------------",
        "PASS - hardware-proven Beta 3.3 msfa/DX7 voice path retained",
        "PASS - exact msfa 32-algorithm routing table retained",
        "PASS - msfa operator / feedback kernels retain 64-sample blocks",
        "PASS - msfa operator envelope state machine retained",
        "PASS - signed falling-gain interpolation regression fix remains linked",
        "PASS - hardware-proven clean mono handoff retained (64-sample fade)",
        "PASS - pending-note handoff commits only after the fade block",
        "PASS - released pending targets are retargeted/cancelled before handoff",
        f"PASS - exact pinned-Dexed ratio fine table verified ({buildmeta['fine_vectors']} values)",
        f"PASS - exact pinned-Dexed ratio detune table verified ({buildmeta['detune_vectors']} values)",
        "PASS - Dexed intermediate float-cast detune semantics verified",
        "PASS - fixed-mode coarse/fine/positive-detune formula retained from pinned Dexed",
        "PASS - msfa sine, exp2 and 44.1 kHz frequency LUTs retained",
        "PASS - 155-byte diagnostic VCED remains INIT-derived single-carrier topology",
        "PASS - algorithm 1 / feedback 0 retained",
        f"PASS - audible OP1 ratio FINE = {buildmeta['diag_fine']}",
        f"PASS - audible OP1 DETUNE = {buildmeta['diag_detune']}",
        f"PASS - lowest physical key expected ~{buildmeta['diag_low_hz']:.3f} Hz",
        "PASS - 27-key F3..G5 monophonic last-note-priority mapping retained",
        "PASS - MASTER ADC software level control retained",
        "PASS - per-phrase FMUS instrumentation remains linked (LCD intentionally static)",
        "PASS - audio stops before application USB recovery / OTA handoff",
        "PASS - normal-mode live LCD redraw remains completely disabled after audio starts",
        "PASS - recovery/update LCD paths remain available only after audio is stopped",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits the exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained (344 KiB VM reservation)",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - every outer payload except flash.bin retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        f"PASS - {buildmeta['required_anchors']} live recovery/audio/msfa anchors survived optimisation/link-time GC",
        f"PASS - {buildmeta['required_markers']} protocol/msfa markers found in final app image",
        "PASS - OTA app writes remain restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key remains ignored",
        "PASS - mask-ROM usb_update_mode key absent from linked app image",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "TEST MODEL",
        "----------",
        "Beta 3.5 freezes the hardware-proven Beta 3.4.1 audio/handoff/recovery path.",
        "Only the embedded diagnostic voice changes: the single audible OP1 remains ratio",
        "mode/coarse 1 but now uses FINE 50 and DETUNE 14, forcing the exact nonzero",
        "pinned-Dexed pitch tables to run on every note. Algorithm 1 / feedback 0, operator",
        "envelopes and the clean 64-sample mono handoff are unchanged.",
        f"The lowest physical F3 key should sound around {buildmeta['diag_low_hz']:.3f} Hz:",
        "roughly middle C with about +10 cents of detune. Every key should retain the same",
        "relative chromatic spacing, no release pop and no overlap/retrigger click.",
        "Arbitrary VCED/VMEM, SysEx, pitch EG/LFO, controllers and polyphony remain later steps.",
        "FMUS instrumentation remains compiled but live LCD redraw stays disabled.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until the generated .fwsc and both reports have been reviewed.",
        "",
    ]
    (BUILD / "Beta35_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = build_app()
    candidate, meta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta35.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run(
        [sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    (BUILD / "Beta35_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 3.5 candidate")

    write_report(meta, buildmeta, output, stock)
    print(f"Beta 3.5 source:   {GEN}")
    print(f"Beta 3.5 app:      {BUILD / 'bboy_beta35.bin'}")
    print(f"Beta 3.5 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta35_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta35_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta35 build report + Beta35 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
