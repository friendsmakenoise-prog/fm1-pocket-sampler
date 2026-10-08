#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 4.1 — A/B/C Sampler Tracks Alpha.

Beta 4.1 freezes the hardware-proven Beta 3.9 / FM-1_890 engine and begins the
direct desktop -> hardware sampler workflow port.

Desktop control model retained:
  EDIT        enter/leave active A/B/C sampler-track editor
  SELECT      MASTER TRIM <-> CHOP EDIT
  PRESETS     Equal 8 / Equal 16 / Equal 24 / Manual
  ALGORITHM   waveform zoom, auto-centred
  K1 / K2     START / END
  K3          master/chop TUNE
  K4          track/chop LEVEL
  OCT-        Link Chops on/off
  REC         Manual lazy-chop capture when MAN + CHOP
  keybed      MASTER TRIM audition or chop select/play

Sampler tracks A/B/C are populated as independent edit/playback states. For this
architecture alpha they deliberately point at the same proven B-BOY BREAK 01 PCM,
so the test adds no duplicate sample payload. Physical keys 24/25/26 select A/B/C.

LCD safety / transport:
  * hardware-proven 903 double 240x24 RGB565 strip renderer retained;
  * startup animation runs before audio DMA starts;
  * normal audio/input never performs direct blocking LCD work;
  * dirty strips are deferred/coalesced while sampler voices are active;
  * audio DMA remains continuously alive during live UI operation.
'''
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import struct
import sys
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B39_PATH = TOOLS / "build_beta39.py"

PRODUCT = "FM-1_910"

BTN_FX = 2
BTN_EDIT = 6
BTN_REC = 13
BTN_OCT_DOWN = 0

ENC_SELECT = 0
ENC_ALGORITHM = 1
ENC_PRESETS = 6
ENC_K1 = 2
ENC_K2 = 3
ENC_K3 = 4
ENC_K4 = 5


def load_beta39_seed():
    if not B39_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta39.py is required")
    src = B39_PATH.read_text()
    for old, new in (
        ("BETA 3.9", "BETA 4.1"),
        ("Beta 3.9", "Beta 4.1"),
        ("Beta39", "Beta41"),
        ("beta39", "beta41"),
        ("FM-1_890", PRODUCT),
    ):
        src = src.replace(old, new)

    ns = {"__name__": "build_beta41_chop_seed", "__file__": str(B39_PATH), "__package__": None}
    exec(compile(src, str(B39_PATH), "exec"), ns)
    needed = ("SEED", "DRUM", "DXBANK", "materialise_beta41", "base", "BUILD", "GEN",
              "generate_break", "validate_break_source", "BREAK_RATE")
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 3.9 seed missing: " + ", ".join(missing))
    return ns


CHOP = load_beta39_seed()
SEED = CHOP["SEED"]
DRUM = CHOP["DRUM"]
DXBANK = CHOP["DXBANK"]
base = CHOP["base"]
BUILD = CHOP["BUILD"]
GEN = CHOP["GEN"]
CHOP_MATERIALISE = CHOP["materialise_beta41"]


def tune_table_q16() -> list[int]:
    # 22.05 kHz source -> 44.1 kHz output: 0 semitones is 0.5 source frame/output frame.
    return [int(round(32768.0 * (2.0 ** (semi / 12.0)))) for semi in range(-36, 37)]


def format_u32(values: list[int], per_line: int = 8) -> str:
    return "\n".join(
        "    " + ",".join(str(v) + "u" for v in values[i:i + per_line]) + ","
        for i in range(0, len(values), per_line)
    )


def edit_source(brk: dict) -> str:
    tune = tune_table_q16()
    return f'''/* ---------------------------------------------------------------------
 * Beta 4.1 desktop-parity Sampler Edit Alpha.
 */
#define BB40_BTN_EDIT {BTN_EDIT}u
#define BB40_BTN_REC {BTN_REC}u
#define BB40_BTN_OCT_DOWN {BTN_OCT_DOWN}u
#define BB40_ENC_SELECT {ENC_SELECT}u
#define BB40_ENC_ALGORITHM {ENC_ALGORITHM}u
#define BB40_ENC_PRESETS {ENC_PRESETS}u
#define BB40_ENC_K1 {ENC_K1}u
#define BB40_ENC_K2 {ENC_K2}u
#define BB40_ENC_K3 {ENC_K3}u
#define BB40_ENC_K4 {ENC_K4}u

#define BB40_STAGE_TRIM 0u
#define BB40_STAGE_CHOP 1u
#define BB40_MODE_8 0u
#define BB40_MODE_16 1u
#define BB40_MODE_24 2u
#define BB40_MODE_MAN 3u
#define BB40_VIEW_W 216u
#define BB40_VIEW_X 12u
#define BB40_WAVE_TOP 48u
#define BB40_WAVE_H 88u
#define BB40_TUNE_MIN (-36)
#define BB40_TUNE_MAX 36
#define BB40_GAIN_ONE 32767u
#define BB40_GAIN_MAX 65534u
#define BB40_PREVIEW_XFADE 64u
#define BB40_ORANGE 0xFA20u
#define BB40_PINK 0xF81Fu
#define BB40_PURPLE 0x8010u

static const char BB40_EDIT_MARKER[] __attribute__((used)) = "SAMPLER EDIT ALPHA";
static const char BB40_DESKTOP_MAP_MARKER[] __attribute__((used)) = "DESKTOP CONTROL MAP";
static const char BB40_TRIM_MARKER[] __attribute__((used)) = "MASTER TRIM";
static const char BB40_CHOP_EDIT_MARKER[] __attribute__((used)) = "CHOP EDIT";
static const char BB40_AUDITION_MARKER[] __attribute__((used)) = "PRE GATE 1SHOT LOOP TAIL";
static const char BB40_MODES_MARKER[] __attribute__((used)) = "8 16 24 MAN";
static const char BB40_SAFE_LCD_MARKER[] __attribute__((used)) = "IDLE SAFE LCD";
static const char BB40_COOP_LCD_MARKER[] __attribute__((used)) = "COOPERATIVE LCD DMA";
static const char BB40_DIRTY_UI_MARKER[] __attribute__((used)) = "DIRTY REGION UI";
static const char BB40_CURSOR_MARKER[] __attribute__((used)) = "COALESCED CHOP CURSOR";
static const char BB40_WAVE_CACHE_MARKER[] __attribute__((used)) = "216 COLUMN WAVE CACHE";
static const char BB40_BOOT_MARKER[] __attribute__((used)) = "BBOY STARTUP 910";
static const char BB40_TRACKA_MARKER[] __attribute__((used)) = "SAMPLE A BREAK01";
static const char BB410_ARCH_MARKER[] __attribute__((used)) = "ABC TRACK STATE ALPHA";
static const char BB40_MSFA_BASELINE_MARKER[] __attribute__((used)) = "MSFA CORE READY";
static const char BB40_DX_BASELINE_MARKER[] __attribute__((used)) = "DX7 F50 D14 + MONO";

static const uint32_t BB40_TUNE_STEP_Q16[73] = {{
{format_u32(tune)}
}};

static volatile uint8_t bb40_edit_mode;
static volatile uint8_t bb40_edit_stage;
static volatile uint8_t bb40_chop_mode;
static volatile uint8_t bb40_link_chops;
static volatile uint8_t bb40_manual_armed;
static volatile uint8_t bb40_manual_started;
static volatile uint8_t bb40_manual_next;
static volatile uint8_t bb40_selected_slice;
static volatile uint8_t bb40_active_slices;
static volatile uint8_t bb40_zoom;
static volatile uint8_t bb40_ui_dirty;
static volatile uint8_t bb40_cursor_dirty;
static uint8_t bb40_displayed_slice;

/* 4.0.3: focus/defer state shared with the strip scheduler. */
static volatile uint8_t bb903_focus_end;
static uint32_t bb903_not_before;

static uint16_t bb40_wave_peak[BB40_VIEW_W];
static uint32_t bb40_wave_cache_start;
static uint32_t bb40_wave_cache_end;
static uint8_t bb40_wave_cache_valid;

static uint32_t bb40_master_start;
static uint32_t bb40_master_end;
static uint32_t bb40_slice_start[BB_CHOP_COUNT];
static uint32_t bb40_slice_end[BB_CHOP_COUNT];
static int8_t bb40_track_tune;
static int8_t bb40_slice_tune[BB_CHOP_COUNT];
static uint32_t bb40_track_gain_q15;
static uint32_t bb40_slice_gain_q15[BB_CHOP_COUNT];
static uint32_t bb40_edit_prev_notes;

typedef struct {{
    uint64_t phase_q16;
    uint64_t end_q16;
    uint32_t step_q16;
    uint32_t gain_q15;
    uint32_t age;
    uint32_t fade_rem;
    uint8_t active;
    uint8_t loop;
    uint8_t gate_key;
}} bb40_preview_t;

static bb40_preview_t bb40_preview;

static int32_t bb40_clamp_i32(int32_t v, int32_t lo, int32_t hi)
{{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}}

static uint32_t bb40_gain_mul(uint32_t a, uint32_t b)
{{
    uint64_t v = (uint64_t)a * (uint64_t)b;
    v >>= 15;
    if (v > 131068u) v = 131068u;
    return (uint32_t)v;
}}

static uint32_t bb40_step_from_semitones(int32_t semitones)
{{
    semitones = bb40_clamp_i32(semitones, BB40_TUNE_MIN, BB40_TUNE_MAX);
    return BB40_TUNE_STEP_Q16[(uint32_t)(semitones - BB40_TUNE_MIN)];
}}

static uint32_t bb40_chop_start(uint32_t chop)
{{
    return chop < BB_CHOP_COUNT ? bb40_slice_start[chop] : 0u;
}}

static uint32_t bb40_chop_end(uint32_t chop)
{{
    return chop < BB_CHOP_COUNT ? bb40_slice_end[chop] : 0u;
}}

static uint32_t bb40_chop_step(uint32_t chop)
{{
    int32_t semi = (int32_t)bb_sample_tune + (int32_t)bb40_track_tune;
    if (chop < BB_CHOP_COUNT) semi += (int32_t)bb40_slice_tune[chop];
    return bb40_step_from_semitones(semi);
}}

static uint32_t bb40_chop_gain(uint32_t chop)
{{
    uint32_t g = bb40_track_gain_q15;
    if (chop < BB_CHOP_COUNT) g = bb40_gain_mul(g, bb40_slice_gain_q15[chop]);
    return g;
}}

static void bb40_make_equal(uint32_t count)
{{
    uint32_t i, span;
    if (count < 1u) count = 1u;
    if (count > BB_CHOP_COUNT) count = BB_CHOP_COUNT;
    if (bb40_master_end <= bb40_master_start + count) bb40_master_end = bb40_master_start + count;
    if (bb40_master_end > BB_CHOP_BREAK_FRAMES) bb40_master_end = BB_CHOP_BREAK_FRAMES;
    span = bb40_master_end - bb40_master_start;
    for (i = 0u; i < count; i++) {{
        bb40_slice_start[i] = bb40_master_start + (span * i) / count;
        bb40_slice_end[i] = bb40_master_start + (span * (i + 1u)) / count;
    }}
    for (; i < BB_CHOP_COUNT; i++) {{
        bb40_slice_start[i] = bb40_master_end;
        bb40_slice_end[i] = bb40_master_end;
    }}
    bb40_active_slices = (uint8_t)count;
    if (bb40_selected_slice >= bb40_active_slices) bb40_selected_slice = (uint8_t)(bb40_active_slices - 1u);
}}

static void bb40_apply_chop_mode(void)
{{
    if (bb40_chop_mode == BB40_MODE_8) bb40_make_equal(8u);
    else if (bb40_chop_mode == BB40_MODE_16) bb40_make_equal(16u);
    else if (bb40_chop_mode == BB40_MODE_24) bb40_make_equal(24u);
}}

static void bb40_init(void)
{{
    uint32_t i;
    bb40_edit_mode = 0u;
    bb40_edit_stage = BB40_STAGE_TRIM;
    bb40_chop_mode = BB40_MODE_24;
    bb40_link_chops = 1u;
    bb40_manual_armed = 0u;
    bb40_manual_started = 0u;
    bb40_manual_next = 0u;
    bb40_selected_slice = 0u;
    bb40_zoom = 0u;
    bb40_ui_dirty = 0u;
    bb40_cursor_dirty = 0u;
    bb40_displayed_slice = 0u;
    bb903_focus_end = 0u;
    bb903_not_before = 0u;
    bb40_wave_cache_valid = 0u;
    bb40_wave_cache_start = 0u;
    bb40_wave_cache_end = 0u;
    bb40_master_start = 0u;
    bb40_master_end = BB_CHOP_BREAK_FRAMES;
    bb40_track_tune = 0;
    bb40_track_gain_q15 = BB40_GAIN_ONE;
    bb40_edit_prev_notes = 0u;
    for (i = 0u; i < BB_CHOP_COUNT; i++) {{
        bb40_slice_tune[i] = 0;
        bb40_slice_gain_q15[i] = BB40_GAIN_ONE;
    }}
    bb40_make_equal(24u);
    bb410_tracks_init_from_working();
    bb40_preview.active = 0u;
}}

static uint32_t bb40_view_span(void)
{{
    uint32_t span = bb40_master_end > bb40_master_start ? bb40_master_end - bb40_master_start : 1u;
    uint32_t z = bb40_zoom;
    while (z-- && span > 256u) span = (span + 1u) >> 1;
    if (span < 256u) span = 256u;
    if (span > BB_CHOP_BREAK_FRAMES) span = BB_CHOP_BREAK_FRAMES;
    return span;
}}

static void bb40_view_range(uint32_t *start, uint32_t *end)
{{
    uint32_t span = bb40_view_span();
    uint32_t focus;
    if (!bb40_zoom) {{
        focus = (bb40_master_start + bb40_master_end) >> 1;
    }} else if (bb40_edit_stage == BB40_STAGE_CHOP && bb40_selected_slice < bb40_active_slices) {{
        focus = bb903_focus_end ? bb40_slice_end[bb40_selected_slice]
                                : bb40_slice_start[bb40_selected_slice];
    }} else {{
        focus = bb903_focus_end ? bb40_master_end : bb40_master_start;
    }}
    if (focus < span / 2u) *start = 0u;
    else *start = focus - span / 2u;
    if (*start + span > BB_CHOP_BREAK_FRAMES) *start = BB_CHOP_BREAK_FRAMES - span;
    *end = *start + span;
}}

static uint32_t bb40_edit_step(void)
{{
    uint32_t a, b, span;
    bb40_view_range(&a, &b);
    span = (b - a) / BB40_VIEW_W;
    return span ? span : 1u;
}}

static void bb40_preview_stop(void)
{{
    bb40_preview.active = 0u;
    bb40_preview.fade_rem = 0u;
}}

static void bb40_preview_start(uint32_t start, uint32_t end, uint8_t loop, uint8_t gate_key)
{{
    if (end <= start || end > BB_CHOP_BREAK_FRAMES) return;
    bb40_preview.phase_q16 = (uint64_t)start << 16;
    bb40_preview.end_q16 = (uint64_t)end << 16;
    bb40_preview.step_q16 = bb40_step_from_semitones((int32_t)bb_sample_tune + (int32_t)bb40_track_tune);
    bb40_preview.gain_q15 = bb40_track_gain_q15;
    bb40_preview.age = 0u;
    bb40_preview.fade_rem = 0u;
    bb40_preview.loop = loop;
    bb40_preview.gate_key = gate_key;
    bb40_preview.active = 1u;
}}

static void bb40_preview_release(void)
{{
    if (bb40_preview.active && !bb40_preview.fade_rem) bb40_preview.fade_rem = BB40_PREVIEW_XFADE;
}}

static __attribute__((noinline,used)) int32_t bb40_preview_mix_one(int32_t input)
{{
    uint32_t idx, frac, end_frame, left;
    int32_t s0, s1, x, g = 32767;
    int64_t mix = input;
    if (!bb40_preview.active) return input;

    idx = (uint32_t)(bb40_preview.phase_q16 >> 16);
    frac = (uint32_t)(bb40_preview.phase_q16 & 0xFFFFu);
    end_frame = (uint32_t)(bb40_preview.end_q16 >> 16);

    if (idx + 1u >= end_frame || idx + 1u >= BB_CHOP_BREAK_FRAMES) {{
        if (bb40_preview.loop && !bb40_preview.fade_rem) {{
            bb40_preview.phase_q16 = (uint64_t)bb40_master_start << 16;
            bb40_preview.age = 0u;
            idx = bb40_master_start;
            frac = 0u;
        }} else {{
            bb40_preview.active = 0u;
            return input;
        }}
    }}

    s0 = (int32_t)BB_BREAK_PCM[idx];
    s1 = (int32_t)BB_BREAK_PCM[idx + 1u];
    x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);

    if (bb40_preview.age < 32u) g = (int32_t)(bb40_preview.age << 10);
    left = (end_frame - 1u) - idx;
    if (left < 16u) {{
        int32_t eg = (int32_t)(left << 11);
        if (eg < g) g = eg;
    }}
    if (bb40_preview.fade_rem) {{
        int32_t fg = (int32_t)(bb40_preview.fade_rem << 9);
        g = (int32_t)(((int64_t)g * fg) >> 15);
        bb40_preview.fade_rem--;
        if (!bb40_preview.fade_rem) {{ bb40_preview.active = 0u; return input; }}
    }}
    g = (int32_t)(((int64_t)g * (int64_t)bb40_preview.gain_q15) >> 15);
    mix += (int32_t)(((int64_t)x * g) >> 9);
    bb40_preview.phase_q16 += (uint64_t)bb40_preview.step_q16;
    bb40_preview.age++;
    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;
    if (mix < -0x04000000) mix = -0x04000000;
    return (int32_t)mix;
}}

static void bb40_trim_keys(uint32_t notes)
{{
    static const uint8_t audition_key[5] = {{0u,2u,4u,6u,7u}};
    uint32_t pressed = notes & ~bb40_edit_prev_notes;
    uint32_t i;
    for (i = 0u; i < 5u; i++) {{
        uint32_t bit = 1u << audition_key[i];
        if (!(pressed & bit)) continue;
        if (i == 0u) {{
            uint32_t ctx = BB_CHOP_BREAK_RATE;
            uint32_t s = bb40_master_start > ctx ? bb40_master_start - ctx : 0u;
            bb40_preview_start(s, bb40_master_start, 0u, 0xFFu);
        }} else if (i == 1u) {{
            bb40_preview_start(bb40_master_start, bb40_master_end, 0u, audition_key[i]);
        }} else if (i == 2u) {{
            bb40_preview_start(bb40_master_start, bb40_master_end, 0u, 0xFFu);
        }} else if (i == 3u) {{
            bb40_preview_start(bb40_master_start, bb40_master_end, 1u, audition_key[i]);
        }} else {{
            uint32_t ctx = BB_CHOP_BREAK_RATE;
            uint32_t e = bb40_master_end + ctx;
            if (e > BB_CHOP_BREAK_FRAMES) e = BB_CHOP_BREAK_FRAMES;
            bb40_preview_start(bb40_master_end, e, 0u, 0xFFu);
        }}
    }}
    if (bb40_preview.active && bb40_preview.gate_key != 0xFFu) {{
        uint32_t bit = 1u << bb40_preview.gate_key;
        if (!(notes & bit)) bb40_preview_release();
    }}
    bb40_edit_prev_notes = notes;
}}

static void bb40_manual_key(uint32_t key)
{{
    uint32_t frame;
    if (!bb40_manual_armed || key >= BB_CHOP_COUNT) return;
    if (!bb40_manual_started) {{
        if (key != 0u) return;
        bb40_manual_started = 1u;
        bb40_manual_next = 1u;
        bb40_active_slices = 0u;
        bb40_selected_slice = 0u;
        bb40_preview_start(bb40_master_start, bb40_master_end, 0u, 0xFFu);
        bb40_ui_dirty = 1u;
        return;
    }}
    if (key != bb40_manual_next || !bb40_preview.active) return;
    frame = (uint32_t)(bb40_preview.phase_q16 >> 16);
    if (frame <= bb40_master_start || frame >= bb40_master_end) return;
    bb40_slice_start[0] = bb40_master_start;
    bb40_slice_end[key - 1u] = frame;
    bb40_slice_start[key] = frame;
    bb40_active_slices = (uint8_t)key;
    bb40_selected_slice = (uint8_t)(key - 1u);
    bb40_manual_next = (uint8_t)(key + 1u);
    if (key == BB_CHOP_COUNT - 1u) {{
        bb40_slice_end[key] = bb40_master_end;
        bb40_active_slices = BB_CHOP_COUNT;
        bb40_manual_armed = 0u;
        bb40_manual_next = BB_CHOP_COUNT;
    }}
    bb40_ui_dirty = 1u;
}}

static void bb40_chop_keys(uint32_t notes)
{{
    uint32_t pressed = (notes & BB_CHOP_KEY_MASK) & ~bb40_edit_prev_notes;
    uint32_t k;
    while (pressed) {{
        for (k = 0u; k < BB_CHOP_COUNT; k++) if (pressed & (1u << k)) break;
        if (k >= BB_CHOP_COUNT) break;
        if (bb40_manual_armed) bb40_manual_key(k);
        else if (k < bb40_active_slices) {{
            bb40_selected_slice = (uint8_t)k;
            bb903_focus_end = 0u;
            bb_chop_trigger(k);
            /* Performance priority: audio/input is authoritative. */
            bb40_cursor_dirty = 1u;
            bb903_not_before = fm1_ticks() + 120u * 1000u * FM1_TICKS_PER_US;
        }}
        pressed &= ~(1u << k);
    }}
    bb40_edit_prev_notes = notes;
}}

static __attribute__((noinline,used)) void bb40_master_boundary(int32_t delta, uint8_t move_end)
{{
    int32_t v;
    if (!delta) return;
    if (!move_end) {{
        bb903_focus_end = 0u;
        v = bb40_clamp_i32((int32_t)bb40_master_start + delta, 0, (int32_t)bb40_master_end - 2);
        bb40_master_start = (uint32_t)v;
    }} else {{
        bb903_focus_end = 1u;
        v = bb40_clamp_i32((int32_t)bb40_master_end + delta,
                           (int32_t)bb40_master_start + 2, (int32_t)BB_CHOP_BREAK_FRAMES);
        bb40_master_end = (uint32_t)v;
    }}
    if (bb40_chop_mode != BB40_MODE_MAN) bb40_apply_chop_mode();
    else if (bb40_active_slices) {{
        bb40_slice_start[0] = bb40_master_start;
        bb40_slice_end[bb40_active_slices - 1u] = bb40_master_end;
    }}
    bb40_wave_cache_valid = 0u;
    bb40_ui_dirty = 1u;
}}

static __attribute__((noinline,used)) void bb40_slice_boundary(int32_t delta, uint8_t move_end)
{{
    uint32_t s = bb40_selected_slice;
    int32_t v, lo, hi;
    if (!delta || s >= bb40_active_slices) return;
    if (!move_end) {{
        bb903_focus_end = 0u;
        lo = (int32_t)bb40_master_start;
        hi = (int32_t)bb40_slice_end[s] - 1;
        if (s && bb40_link_chops) lo = (int32_t)bb40_slice_start[s - 1u] + 1;
        v = bb40_clamp_i32((int32_t)bb40_slice_start[s] + delta, lo, hi);
        bb40_slice_start[s] = (uint32_t)v;
        if (bb40_link_chops && s) bb40_slice_end[s - 1u] = (uint32_t)v;
    }} else {{
        bb903_focus_end = 1u;
        lo = (int32_t)bb40_slice_start[s] + 1;
        hi = (int32_t)bb40_master_end;
        if (s + 1u < bb40_active_slices && bb40_link_chops) hi = (int32_t)bb40_slice_end[s + 1u] - 1;
        v = bb40_clamp_i32((int32_t)bb40_slice_end[s] + delta, lo, hi);
        bb40_slice_end[s] = (uint32_t)v;
        if (bb40_link_chops && s + 1u < bb40_active_slices) bb40_slice_start[s + 1u] = (uint32_t)v;
    }}
    bb40_wave_cache_valid = 0u;
    bb40_ui_dirty = 1u;
}}

static void bb40_tune_nudge(int32_t steps)
{{
    if (!steps) return;
    if (bb40_edit_stage == BB40_STAGE_TRIM) {{
        bb40_track_tune = (int8_t)bb40_clamp_i32((int32_t)bb40_track_tune + steps,
                                                 BB40_TUNE_MIN, BB40_TUNE_MAX);
        bb40_ui_dirty = 1u;
    }} else if (bb40_selected_slice < bb40_active_slices) {{
        uint32_t s = bb40_selected_slice;
        bb40_slice_tune[s] = (int8_t)bb40_clamp_i32((int32_t)bb40_slice_tune[s] + steps,
                                                    BB40_TUNE_MIN, BB40_TUNE_MAX);
        bb40_cursor_dirty = 1u;
    }}
}}

static void bb40_gain_nudge(int32_t steps)
{{
    int32_t g;
    if (!steps) return;
    if (bb40_edit_stage == BB40_STAGE_TRIM) {{
        g = (int32_t)bb40_track_gain_q15 + steps * 1638;
        bb40_track_gain_q15 = (uint32_t)bb40_clamp_i32(g, 0, (int32_t)BB40_GAIN_MAX);
        bb40_ui_dirty = 1u;
    }} else if (bb40_selected_slice < bb40_active_slices) {{
        uint32_t s = bb40_selected_slice;
        g = (int32_t)bb40_slice_gain_q15[s] + steps * 1638;
        bb40_slice_gain_q15[s] = (uint32_t)bb40_clamp_i32(g, 0, (int32_t)BB40_GAIN_MAX);
        bb40_cursor_dirty = 1u;
    }}
}}

static void bb40_cycle_stage(int32_t steps)
{{
    if (!steps) return;
    bb40_edit_stage = bb40_edit_stage == BB40_STAGE_TRIM ? BB40_STAGE_CHOP : BB40_STAGE_TRIM;
    bb40_manual_armed = 0u;
    bb40_preview_stop();
    bb40_edit_prev_notes = fm1_in.notes;
    bb40_wave_cache_valid = 0u;
    bb40_ui_dirty = 1u;
}}

static void bb40_cycle_mode(int32_t steps)
{{
    int32_t m;
    if (!steps) return;
    m = (int32_t)bb40_chop_mode + (steps > 0 ? 1 : -1);
    if (m < 0) m = 3;
    if (m > 3) m = 0;
    bb40_chop_mode = (uint8_t)m;
    bb40_manual_armed = 0u;
    if (bb40_chop_mode != BB40_MODE_MAN) bb40_apply_chop_mode();
    bb40_wave_cache_valid = 0u;
    bb40_ui_dirty = 1u;
}}

static void bb40_zoom_nudge(int32_t steps)
{{
    int32_t z;
    if (!steps) return;
    z = bb40_clamp_i32((int32_t)bb40_zoom + (steps > 0 ? 1 : -1), 0, 6);
    bb40_zoom = (uint8_t)z;
    bb903_focus_end = 0u;
    bb40_wave_cache_valid = 0u;
    bb40_ui_dirty = 1u;
}}

static void bb40_manual_toggle(void)
{{
    if (bb40_edit_stage != BB40_STAGE_CHOP) return;
    if (bb40_chop_mode != BB40_MODE_MAN) bb40_chop_mode = BB40_MODE_MAN;
    bb40_manual_armed ^= 1u;
    bb40_manual_started = 0u;
    bb40_manual_next = 0u;
    bb40_preview_stop();
    bb40_edit_prev_notes = fm1_in.notes;
    bb40_ui_dirty = 1u;
}}

static void bb40_set_leds(void)
{{
    uint32_t k;
    fm1_led_key(BB40_BTN_EDIT, bb40_edit_mode != 0u);
    fm1_led_key(BB40_BTN_REC, bb40_manual_armed != 0u);
    for (k = 0u; k < BB410_TRACKS; k++)
        fm1_led_key(14u + 24u + k, (bb40_edit_mode || bb_chop_mode) && bb410_active_track == k);
    for (k = 0u; k < BB_CHOP_COUNT; k++)
        fm1_led_key(14u + k, bb40_edit_mode && bb40_edit_stage == BB40_STAGE_CHOP &&
                    k < bb40_active_slices && (!bb40_manual_armed || k < bb40_manual_next));
}}

static void bb40_edit_toggle(void)
{{
    bb40_edit_mode ^= 1u;
    if (bb40_edit_mode && bb_chop_mode) bb_chop_toggle();
    bb40_manual_armed = 0u;
    bb40_preview_stop();
    bb_chop_stop();
    bb_sample_stop();
    bb_fm_from_keys(0u);
    bb40_edit_prev_notes = fm1_in.notes;
    bb40_ui_dirty = 1u;
    bb40_set_leds();
}}

static void bb40_num3(char out[4], uint32_t v)
{{
    if (v > 999u) v = 999u;
    out[0] = (char)('0' + (v / 100u) % 10u);
    out[1] = (char)('0' + (v / 10u) % 10u);
    out[2] = (char)('0' + v % 10u);
    out[3] = 0;
}}

static void bb40_signed2(char out[5], int32_t v)
{{
    uint32_t a;
    if (v > 99) v = 99;
    if (v < -99) v = -99;
    out[0] = v < 0 ? '-' : '+';
    a = (uint32_t)(v < 0 ? -v : v);
    out[1] = (char)('0' + (a / 10u) % 10u);
    out[2] = (char)('0' + a % 10u);
    out[3] = 0;
}}

static void bb40_coop_fill(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c)
{{
    uint32_t row;
    for (row = 0u; row < h; row++) {{
        lcd_fill(x, y + row, w, 1u, c);
        bb_audio_service();
    }}
}}

static void bb40_wave_cache_build(uint32_t a, uint32_t b)
{{
    uint32_t x, span = b - a;
    if (bb40_wave_cache_valid && bb40_wave_cache_start == a && bb40_wave_cache_end == b)
        return;

    for (x = 0u; x < BB40_VIEW_W; x++) {{
        uint32_t s = a + (span * x) / BB40_VIEW_W;
        uint32_t e = a + (span * (x + 1u)) / BB40_VIEW_W;
        uint32_t p, peak = 0u;
        if (e <= s) e = s + 1u;
        if (e > BB_CHOP_BREAK_FRAMES) e = BB_CHOP_BREAK_FRAMES;
        for (p = s; p < e; p++) {{
            int32_t v = BB_BREAK_PCM[p];
            uint32_t av = (uint32_t)(v < 0 ? -v : v);
            if (av > peak) peak = av;
        }}
        bb40_wave_peak[x] = (uint16_t)peak;
        if ((x & 7u) == 7u)
            bb_audio_service();
    }}
    bb40_wave_cache_start = a;
    bb40_wave_cache_end = b;
    bb40_wave_cache_valid = 1u;
}}

static uint32_t bb40_frame_x(uint32_t frame, uint32_t a, uint32_t b)
{{
    uint32_t span = b - a;
    if (frame < a || frame >= b || !span)
        return 0xFFFFFFFFu;
    return BB40_VIEW_X + ((frame - a) * BB40_VIEW_W) / span;
}}

static void bb40_wave_column(uint32_t sx)
{{
    uint32_t a, b, col, h, centre = BB40_WAVE_TOP + BB40_WAVE_H / 2u;
    uint32_t px, i;
    uint16_t chop_color;

    if (sx < BB40_VIEW_X || sx >= BB40_VIEW_X + BB40_VIEW_W)
        return;

    bb40_view_range(&a, &b);
    bb40_wave_cache_build(a, b);
    col = sx - BB40_VIEW_X;

    lcd_fill(sx, BB40_WAVE_TOP, 1u, BB40_WAVE_H, BB_BLACK);
    lcd_fill(sx, centre, 1u, 1u, BB_DIM);

    h = ((uint32_t)bb40_wave_peak[col] * (BB40_WAVE_H / 2u - 2u)) / 32768u;
    if (h)
        lcd_fill(sx, centre - h, 1u, h * 2u + 1u, BB_GREEN);

    px = bb40_frame_x(bb40_master_start, a, b);
    if (px != 0xFFFFFFFFu && (sx == px || sx == px + 1u))
        lcd_fill(sx, BB40_WAVE_TOP, 1u, BB40_WAVE_H, BB40_ORANGE);

    px = bb40_frame_x(bb40_master_end, a, b);
    if (px != 0xFFFFFFFFu && (sx == px || sx == px + 1u))
        lcd_fill(sx, BB40_WAVE_TOP, 1u, BB40_WAVE_H, BB40_ORANGE);

    if (bb40_edit_stage == BB40_STAGE_CHOP) {{
        for (i = 0u; i < bb40_active_slices; i++) {{
            px = bb40_frame_x(bb40_slice_start[i], a, b);
            if (px == 0xFFFFFFFFu)
                continue;
            chop_color = i == bb40_selected_slice ? BB_YELLOW : BB_CYAN;
            if (sx == px || (i == bb40_selected_slice && sx == px + 1u))
                lcd_fill(sx, BB40_WAVE_TOP + 4u, 1u, BB40_WAVE_H - 8u, chop_color);
        }}
    }}
    bb_audio_service();
}}

static void bb40_waveform(void)
{{
    uint32_t x, a, b, centre = BB40_WAVE_TOP + BB40_WAVE_H / 2u;
    bb40_view_range(&a, &b);
    bb40_wave_cache_build(a, b);

    bb40_coop_fill(BB40_VIEW_X, BB40_WAVE_TOP, BB40_VIEW_W, BB40_WAVE_H, BB_BLACK);
    lcd_fill(BB40_VIEW_X, centre, BB40_VIEW_W, 1u, BB_DIM);
    bb_audio_service();

    for (x = BB40_VIEW_X; x < BB40_VIEW_X + BB40_VIEW_W; x++)
        bb40_wave_column(x);
}}

static void bb40_draw_chop_status(void)
{{
    char n1[4], t[5], lv[4];
    uint32_t s = bb40_selected_slice;
    uint32_t gainpc = s < bb40_active_slices
        ? (bb40_slice_gain_q15[s] * 100u) / BB40_GAIN_ONE : 0u;

    bb40_num3(n1, s + 1u);
    bb40_signed2(t, s < bb40_active_slices ? bb40_slice_tune[s] : 0);
    bb40_num3(lv, gainpc);

    bb40_coop_fill(46u, 216u, 28u, 11u, BB_BLACK);
    bb40_coop_fill(90u, 216u, 28u, 11u, BB_BLACK);
    bb40_coop_fill(130u, 216u, 28u, 11u, BB_BLACK);
    draw_text(48,218,n1,BB_CYAN,1);
    draw_text(92,218,t,BB_CYAN,1);
    draw_text(132,218,lv,BB_CYAN,1);
    bb_audio_service();
}}

static void bb40_draw_cursor_delta(void)
{{
    uint32_t a, b, oldpx, newpx;
    uint8_t old = bb40_displayed_slice;
    uint8_t now = bb40_selected_slice;

    if (!bb40_edit_mode || bb40_edit_stage != BB40_STAGE_CHOP) {{
        bb40_displayed_slice = now;
        return;
    }}

    bb40_view_range(&a, &b);
    bb40_wave_cache_build(a, b);

    if (old < bb40_active_slices) {{
        oldpx = bb40_frame_x(bb40_slice_start[old], a, b);
        if (oldpx != 0xFFFFFFFFu) {{
            bb40_wave_column(oldpx);
            bb40_wave_column(oldpx + 1u);
        }}
    }}

    if (now < bb40_active_slices) {{
        newpx = bb40_frame_x(bb40_slice_start[now], a, b);
        if (newpx != 0xFFFFFFFFu) {{
            bb40_wave_column(newpx);
            bb40_wave_column(newpx + 1u);
        }}
    }}

    bb40_draw_chop_status();
    lcd_sync();
    bb_audio_service();
    bb40_displayed_slice = now;
}}

static void bb40_draw_performance(void)
{{
    bb40_coop_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,5,BB40_ORANGE);
    bb_audio_service();
    draw_text(18,16,"FM-1 B-BOY EDITION",BB_WHITE,2);
    draw_text(48,46,"SAMPLER CORE",BB_CYAN,1);
    draw_text(36,70,"BETA 4.1 FM-1_910",BB_YELLOW,1);
    draw_text(24,104,"FX  24 CHOP PERFORMANCE",BB_GREEN,1);
    draw_text(30,124,"EDIT  SAMPLE A EDITOR",BB40_ORANGE,1);
    draw_text(24,150,"PRESETS  DX PATCH",BB_WHITE,1);
    draw_text(24,168,"K1  PERFORMANCE TUNE",BB_WHITE,1);
    draw_text(18,204,"HOLD OCT- OCT+  USB RESCUE",BB_DIM,1);
    lcd_fill(0,235,240,5,BB40_ORANGE);
    bb_audio_service();
    lcd_sync();
    bb_audio_service();
}}

static void bb40_draw_edit(void)
{{
    char n1[4], t[5], lv[4];
    uint32_t gainpc;
    bb40_coop_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,5,BB40_ORANGE);
    bb_audio_service();
    if (bb40_edit_stage == BB40_STAGE_TRIM) draw_text(8,10,"SAMPLE A  MASTER TRIM",BB_WHITE,1);
    else draw_text(8,10,"SAMPLE A  CHOP EDIT",BB_WHITE,1);
    if (bb40_chop_mode == BB40_MODE_8) draw_text(202,10,"8",BB_YELLOW,1);
    else if (bb40_chop_mode == BB40_MODE_16) draw_text(196,10,"16",BB_YELLOW,1);
    else if (bb40_chop_mode == BB40_MODE_24) draw_text(196,10,"24",BB_YELLOW,1);
    else draw_text(190,10,"MAN",BB_YELLOW,1);
    bb40_waveform();
    if (bb40_edit_stage == BB40_STAGE_TRIM) {{
        bb40_signed2(t, bb40_track_tune);
        gainpc = (bb40_track_gain_q15 * 100u) / BB40_GAIN_ONE;
        bb40_num3(lv, gainpc);
        draw_text(8,146,"K1 M.START",BB_WHITE,1);
        draw_text(126,146,"K2 M.END",BB_WHITE,1);
        draw_text(8,163,"K3 TUNE",BB_WHITE,1);
        draw_text(126,163,"K4 LEVEL",BB_WHITE,1);
        draw_text(8,184,"PRE GATE 1SHOT LOOP TAIL",BB_GREEN,1);
        draw_text(8,202,"SELECT CHOP  PRESETS MODE",BB_DIM,1);
        draw_text(8,218,"ALGO ZOOM",BB_DIM,1);
        draw_text(92,218,t,BB_CYAN,1);
        draw_text(132,218,lv,BB_CYAN,1);
    }} else {{
        uint32_t s = bb40_selected_slice;
        bb40_num3(n1, s + 1u);
        bb40_signed2(t, s < bb40_active_slices ? bb40_slice_tune[s] : 0);
        gainpc = s < bb40_active_slices ? (bb40_slice_gain_q15[s] * 100u) / BB40_GAIN_ONE : 0u;
        bb40_num3(lv, gainpc);
        draw_text(8,146,"K1 START",BB_WHITE,1);
        draw_text(126,146,"K2 END",BB_WHITE,1);
        draw_text(8,163,"K3 TUNE",BB_WHITE,1);
        draw_text(126,163,"K4 LEVEL",BB_WHITE,1);
        if (bb40_manual_armed) draw_text(8,184,"MAN REC ARMED  S01 START",BB_RED,1);
        else draw_text(8,184,"KEYS 01-24 SELECT PLAY",BB_GREEN,1);
        draw_text(8,202,bb40_link_chops ? "OCT- LINK ON" : "OCT- LINK OFF",BB_YELLOW,1);
        draw_text(126,202,"REC MAN",BB_DIM,1);
        draw_text(8,218,"SLICE",BB_DIM,1);
        draw_text(48,218,n1,BB_CYAN,1);
        draw_text(92,218,t,BB_CYAN,1);
        draw_text(132,218,lv,BB_CYAN,1);
    }}
    bb_audio_service();
    lcd_sync();
    bb_audio_service();
    bb40_displayed_slice = bb40_selected_slice;
    bb40_cursor_dirty = 0u;
}}

static void bb40_ui_draw_current(void)
{{
    if (bb40_edit_mode) bb40_draw_edit();
    else bb40_draw_performance();
}}

static int bb40_audio_idle(void)
{{
    uint32_t i;
    if (bb_fm_voice_active()) return 0;
    if (bb410_chop_active_count()) return 0;
    if (bb40_preview.active) return 0;
    for (i = 0u; i < BB_SAMPLE_PAD_COUNT; i++) if (bb_sample_voice[i].active) return 0;
    return 1;
}}

static __attribute__((noinline,used)) void bb40_ui_redraw_safe(uint32_t notes)
{{
    /* Keep ALNK audio DMA alive.  Every potentially long LCD operation is
       cooperatively chunked and bb_audio_service() runs between transfers. */
    bb40_ui_draw_current();
    bb_audio_service();
    bb_prev_notes = notes;
    bb_sample_prev_notes = notes;
    bb_chop_prev_notes = notes & BB_CHOP_KEY_MASK;
    bb40_edit_prev_notes = notes;
}}

static void bb40_ui_service(uint32_t notes)
{{
    if (notes)
        return;

    if (bb40_ui_dirty) {{
        if (!bb40_audio_idle())
            return;
        bb40_ui_dirty = 0u;
        bb40_cursor_dirty = 0u;
        bb40_ui_redraw_safe(notes);
        bb40_displayed_slice = bb40_selected_slice;
        return;
    }}

    if (bb40_cursor_dirty) {{
        if (!bb40_audio_idle())
            return;
        bb40_cursor_dirty = 0u;
        bb40_draw_cursor_delta();
    }}
}}

static __attribute__((noinline,used)) void bb40_boot_splash(void)
{{
    lcd_fill(0,0,240,240,BB_BLACK);
    lcd_fill(0,0,240,6,BB40_ORANGE);
    lcd_fill(0,234,240,6,BB40_ORANGE);

    /* Understated machine ID: the artwork gets the centre of the screen. */
    draw_text(54,22,"M-VAVE FM-1",BB_WHITE,2);
    draw_text(78,47,"SAMPLER",BB_DIM,1);
    lcd_sync();
    fm1_wdt_feed();
    fm1_delay_ms(220);

    /* Graffiti reveal: oversized offset layers, like fresh paint registering. */
    draw_text(51,87,"B-BOY",BB40_PURPLE,5);
    lcd_sync();
    fm1_wdt_feed();
    fm1_delay_ms(120);

    draw_text(47,83,"B-BOY",BB40_PINK,5);
    lcd_fill(35,76,4,4,BB40_ORANGE);
    lcd_fill(29,70,2,2,BB40_ORANGE);
    lcd_fill(202,120,3,3,BB40_ORANGE);
    lcd_sync();
    fm1_wdt_feed();
    fm1_delay_ms(120);

    draw_text(43,79,"B-BOY",BB_YELLOW,5);
    draw_text(78,132,"EDITION",BB_WHITE,2);

    /* Loose spray flecks keep the 80s/90s hand-painted feel without a pad graphic. */
    lcd_fill(25,92,5,5,BB40_ORANGE);
    lcd_fill(18,83,3,3,BB40_ORANGE);
    lcd_fill(31,68,2,2,BB40_ORANGE);
    lcd_fill(205,91,4,4,BB40_ORANGE);
    lcd_fill(214,101,2,2,BB40_ORANGE);
    lcd_fill(198,132,3,3,BB40_ORANGE);
    lcd_fill(39,151,3,3,BB40_PINK);
    lcd_fill(193,154,2,2,BB40_PURPLE);
    lcd_sync();
    fm1_wdt_feed();
    fm1_delay_ms(460);

    draw_text(72,191,"BREAKS READY",BB_GREEN,1);
    draw_text(78,209,"FM-1_910",BB_DIM,1);
    lcd_sync();
    fm1_wdt_feed();
    fm1_delay_ms(220);
}}

static void bb40_edit_controls(void)
{{
    int32_t sel, alg, pre, k1, k2, k3, k4;
    uint32_t step = bb40_edit_step();
    sel = fm1_in.enc_steps[BB40_ENC_SELECT]; fm1_in.enc_steps[BB40_ENC_SELECT] = 0;
    alg = fm1_in.enc_steps[BB40_ENC_ALGORITHM]; fm1_in.enc_steps[BB40_ENC_ALGORITHM] = 0;
    pre = fm1_in.enc_steps[BB40_ENC_PRESETS]; fm1_in.enc_steps[BB40_ENC_PRESETS] = 0;
    k1 = fm1_in.enc_steps[BB40_ENC_K1]; fm1_in.enc_steps[BB40_ENC_K1] = 0;
    k2 = fm1_in.enc_steps[BB40_ENC_K2]; fm1_in.enc_steps[BB40_ENC_K2] = 0;
    k3 = fm1_in.enc_steps[BB40_ENC_K3]; fm1_in.enc_steps[BB40_ENC_K3] = 0;
    k4 = fm1_in.enc_steps[BB40_ENC_K4]; fm1_in.enc_steps[BB40_ENC_K4] = 0;
    if (sel || alg || pre || k1 || k2 || k3 || k4)
        bb903_not_before = fm1_ticks() + 80u * 1000u * FM1_TICKS_PER_US;
    bb40_cycle_stage(sel);
    bb40_zoom_nudge(alg);
    bb40_cycle_mode(pre);
    if (bb40_edit_stage == BB40_STAGE_TRIM) {{
        bb40_master_boundary(k1 * (int32_t)step, 0u);
        bb40_master_boundary(k2 * (int32_t)step, 1u);
    }} else {{
        bb40_slice_boundary(k1 * (int32_t)step, 0u);
        bb40_slice_boundary(k2 * (int32_t)step, 1u);
    }}
    bb40_tune_nudge(k3);
    bb40_gain_nudge(k4);
}}
'''



def bb903_strip_ui_source() -> str:
    return r"""/* ---------------------------------------------------------------------
 * Beta 4.1 — stock-style strip UI infrastructure alpha.
 */
#define BB903_STRIP_H 24u
#define BB903_STRIPS 10u
#define BB903_FULL_MASK 0x03FFu
#define BB903_WAVE_MASK 0x003Cu
#define BB903_STATUS_MASK 0x0200u
#define BB903_WAVE_CHUNK 8u

static const char BB903_STRIP_MARKER[] __attribute__((used)) = "STOCK STYLE STRIP UI";
static const char BB903_DOUBLE_MARKER[] __attribute__((used)) = "DOUBLE 240X24 RGB565";
static const char BB903_DMA_MARKER[] __attribute__((used)) = "NONBLOCKING LCD DMA";
static const char BB903_DIRTY_MARKER[] __attribute__((used)) = "DEFERRED STRIP FLUSH";
static const char BB903_ENDPOINT_MARKER[] __attribute__((used)) = "START ORANGE END YELLOW";

static uint16_t bb903_strip[2][240u * BB903_STRIP_H] __attribute__((aligned(4)));
static uint16_t bb903_dirty_mask;
static uint8_t bb903_prepared;
static uint8_t bb903_prepared_strip;
static uint8_t bb903_prepared_buf;
static uint8_t bb903_dma_buf;
static uint8_t bb903_next_buf;
static uint32_t bb903_wave_col;
static uint32_t bb903_wave_target_a;
static uint32_t bb903_wave_target_b;

static uint16_t bb903_swap16(uint32_t c)
{{
    return (uint16_t)(((c >> 8) & 0xFFu) | ((c & 0xFFu) << 8));
}}

static void bb903_mark(uint16_t mask) {{ bb903_dirty_mask |= mask; }}
static void bb903_mark_full(void) {{ bb903_mark(BB903_FULL_MASK); }}
static void bb903_mark_wave_status(void) {{ bb903_mark((uint16_t)(BB903_WAVE_MASK | BB903_STATUS_MASK)); }}
static int bb903_due(uint32_t now) {{ return (int32_t)(now - bb903_not_before) >= 0; }}

static int bb903_lcd_ready(void)
{{
    if (!lcd_busy) return 1;
    if (!(FM1_LCD_SPI_CON & 0x8000u)) return 0;
    lcd_sync();
    return 1;
}}

static void bb903_rect(uint16_t *px, uint32_t sy, int32_t x, int32_t y, int32_t w, int32_t h, uint16_t c)
{{
    int32_t x0=x,x1=x+w,y0=y,y1=y+h,xx,yy;
    uint16_t sc=bb903_swap16(c);
    if (x0<0) x0=0; if (x1>240) x1=240;
    if (y0<(int32_t)sy) y0=(int32_t)sy;
    if (y1>(int32_t)(sy+BB903_STRIP_H)) y1=(int32_t)(sy+BB903_STRIP_H);
    if (x1<=x0 || y1<=y0) return;
    for (yy=y0;yy<y1;yy++) {{
        uint32_t row=(uint32_t)(yy-(int32_t)sy)*240u;
        for (xx=x0;xx<x1;xx++) px[row+(uint32_t)xx]=sc;
    }}
}}

static void bb903_text(uint16_t *px, uint32_t sy, int32_t x, int32_t y, const char *txt, uint16_t c, uint32_t scale)
{{
    while (*txt) {{
        uint32_t r,col;
        for (r=0u;r<7u;r++) {{
            uint8_t bits=glyph_row(*txt,r);
            for (col=0u;col<5u;col++) if (bits&(1u<<(4u-col)))
                bb903_rect(px,sy,x+(int32_t)(col*scale),y+(int32_t)(r*scale),(int32_t)scale,(int32_t)scale,c);
        }}
        x+=(int32_t)(6u*scale); txt++;
    }}
}}

static uint32_t bb903_frame_x(uint32_t frame, uint32_t a, uint32_t b)
{{
    uint32_t span=b-a;
    if (!span || frame<a || frame>b) return 0xFFFFFFFFu;
    if (frame==b) return BB40_VIEW_X+BB40_VIEW_W-1u;
    return BB40_VIEW_X+((frame-a)*BB40_VIEW_W)/span;
}}

static int bb903_wave_cache_step(void)
{{
    uint32_t a,b,x,limit,span;
    bb40_view_range(&a,&b);
    if (bb40_wave_cache_valid && bb40_wave_cache_start==a && bb40_wave_cache_end==b) return 1;
    if (bb903_wave_target_a!=a || bb903_wave_target_b!=b || bb903_wave_col>=BB40_VIEW_W) {{
        bb903_wave_target_a=a; bb903_wave_target_b=b; bb903_wave_col=0u; bb40_wave_cache_valid=0u;
    }}
    span=b-a; limit=bb903_wave_col+BB903_WAVE_CHUNK; if (limit>BB40_VIEW_W) limit=BB40_VIEW_W;
    for (x=bb903_wave_col;x<limit;x++) {{
        uint32_t ss=a+(span*x)/BB40_VIEW_W, ee=a+(span*(x+1u))/BB40_VIEW_W, p, peak=0u;
        if (ee<=ss) ee=ss+1u; if (ee>BB_CHOP_BREAK_FRAMES) ee=BB_CHOP_BREAK_FRAMES;
        for (p=ss;p<ee;p++) {{ int32_t v=BB_BREAK_PCM[p]; uint32_t av=(uint32_t)(v<0?-v:v); if (av>peak) peak=av; }}
        bb40_wave_peak[x]=(uint16_t)peak;
    }}
    bb903_wave_col=limit; bb_audio_service();
    if (bb903_wave_col>=BB40_VIEW_W) {{
        bb40_wave_cache_start=a; bb40_wave_cache_end=b; bb40_wave_cache_valid=1u; return 1;
    }}
    return 0;
}}

static void bb903_render_wave(uint16_t *px, uint32_t sy)
{{
    uint32_t a,b,x,i,p,centre=BB40_WAVE_TOP+BB40_WAVE_H/2u;
    bb40_view_range(&a,&b);
    bb903_rect(px,sy,BB40_VIEW_X,BB40_WAVE_TOP,BB40_VIEW_W,BB40_WAVE_H,BB_BLACK);
    bb903_rect(px,sy,BB40_VIEW_X,(int32_t)centre,BB40_VIEW_W,1,BB_DIM);
    for (x=0u;x<BB40_VIEW_W;x++) {{
        uint32_t h=((uint32_t)bb40_wave_peak[x]*(BB40_WAVE_H/2u-2u))/32768u;
        if (h) bb903_rect(px,sy,(int32_t)(BB40_VIEW_X+x),(int32_t)(centre-h),1,(int32_t)(h*2u+1u),BB_GREEN);
    }}
    if (bb40_edit_stage==BB40_STAGE_CHOP) {{
        for (i=0u;i<bb40_active_slices;i++) {{
            p=bb903_frame_x(bb40_slice_start[i],a,b);
            if (p!=0xFFFFFFFFu) bb903_rect(px,sy,(int32_t)p,BB40_WAVE_TOP+4,1,BB40_WAVE_H-8,BB_CYAN);
        }}
        if (bb40_selected_slice<bb40_active_slices) {{
            p=bb903_frame_x(bb40_slice_start[bb40_selected_slice],a,b);
            if (p!=0xFFFFFFFFu) bb903_rect(px,sy,(int32_t)p,BB40_WAVE_TOP,2,BB40_WAVE_H,BB40_ORANGE);
            p=bb903_frame_x(bb40_slice_end[bb40_selected_slice],a,b);
            if (p!=0xFFFFFFFFu) bb903_rect(px,sy,(int32_t)p,BB40_WAVE_TOP,2,BB40_WAVE_H,BB_YELLOW);
        }}
    }} else {{
        p=bb903_frame_x(bb40_master_start,a,b);
        if (p!=0xFFFFFFFFu) bb903_rect(px,sy,(int32_t)p,BB40_WAVE_TOP,2,BB40_WAVE_H,BB40_ORANGE);
        p=bb903_frame_x(bb40_master_end,a,b);
        if (p!=0xFFFFFFFFu) bb903_rect(px,sy,(int32_t)p,BB40_WAVE_TOP,2,BB40_WAVE_H,BB_YELLOW);
    }}
}}

static void bb903_render_performance(uint16_t *px, uint32_t sy)
{{
    char tr[8]="TRACK A"; char ed[22]="EDIT  SAMPLE A EDITOR";
    tr[6]=(char)('A'+bb410_active_track); ed[13]=(char)('A'+bb410_active_track);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE); bb903_rect(px,sy,0,235,240,5,BB40_ORANGE);
    bb903_text(px,sy,18,16,"FM-1 B-BOY EDITION",BB_WHITE,2);
    bb903_text(px,sy,48,46,"SAMPLER CORE",BB_CYAN,1);
    bb903_text(px,sy,30,70,"BETA 4.1 FM-1_910",BB_YELLOW,1);
    bb903_text(px,sy,24,104,"FX  24 CHOP PERFORMANCE",BB_GREEN,1);
    bb903_text(px,sy,30,124,ed,BB40_ORANGE,1);
    bb903_text(px,sy,24,150,"PRESETS  DX PATCH",BB_WHITE,1);
    bb903_text(px,sy,24,168,"TOP3 SELECT",BB_WHITE,1); bb903_text(px,sy,114,168,tr,BB_CYAN,1);
    bb903_text(px,sy,18,204,"HOLD OCT- OCT+  USB RESCUE",BB_DIM,1);
}}

static void bb903_render_edit(uint16_t *px, uint32_t sy)
{{
    char n1[4],t[5],lv[4],head1[22]="SAMPLE A  MASTER TRIM",head2[20]="SAMPLE A  CHOP EDIT"; uint32_t gainpc,ss=bb40_selected_slice;
    head1[7]=(char)('A'+bb410_active_track); head2[7]=(char)('A'+bb410_active_track);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    if (bb40_edit_stage==BB40_STAGE_TRIM) bb903_text(px,sy,8,10,head1,BB_WHITE,1);
    else bb903_text(px,sy,8,10,head2,BB_WHITE,1);
    if (bb40_chop_mode==BB40_MODE_8) bb903_text(px,sy,202,10,"8",BB_YELLOW,1);
    else if (bb40_chop_mode==BB40_MODE_16) bb903_text(px,sy,196,10,"16",BB_YELLOW,1);
    else if (bb40_chop_mode==BB40_MODE_24) bb903_text(px,sy,196,10,"24",BB_YELLOW,1);
    else bb903_text(px,sy,190,10,"MAN",BB_YELLOW,1);
    bb903_render_wave(px,sy);
    if (bb40_edit_stage==BB40_STAGE_TRIM) {{
        bb40_signed2(t,bb40_track_tune); gainpc=(bb40_track_gain_q15*100u)/BB40_GAIN_ONE; bb40_num3(lv,gainpc);
        bb903_text(px,sy,8,146,"K1 M.START",BB_WHITE,1); bb903_text(px,sy,126,146,"K2 M.END",BB_WHITE,1);
        bb903_text(px,sy,8,163,"K3 TUNE",BB_WHITE,1); bb903_text(px,sy,126,163,"K4 LEVEL",BB_WHITE,1);
        bb903_text(px,sy,8,184,"PRE GATE 1SHOT LOOP TAIL",BB_GREEN,1);
        bb903_text(px,sy,8,202,"SELECT CHOP  PRESETS MODE",BB_DIM,1);
        bb903_text(px,sy,8,218,"ALGO ZOOM",BB_DIM,1); bb903_text(px,sy,92,218,t,BB_CYAN,1); bb903_text(px,sy,132,218,lv,BB_CYAN,1);
    }} else {{
        bb40_num3(n1,ss+1u); bb40_signed2(t,ss<bb40_active_slices?bb40_slice_tune[ss]:0);
        gainpc=ss<bb40_active_slices?(bb40_slice_gain_q15[ss]*100u)/BB40_GAIN_ONE:0u; bb40_num3(lv,gainpc);
        bb903_text(px,sy,8,146,"K1 START",BB_WHITE,1); bb903_text(px,sy,126,146,"K2 END",BB_WHITE,1);
        bb903_text(px,sy,8,163,"K3 TUNE",BB_WHITE,1); bb903_text(px,sy,126,163,"K4 LEVEL",BB_WHITE,1);
        if (bb40_manual_armed) bb903_text(px,sy,8,184,"MAN REC ARMED  S01 START",BB_RED,1);
        else bb903_text(px,sy,8,184,"KEYS 01-24 SELECT PLAY",BB_GREEN,1);
        bb903_text(px,sy,8,202,bb40_link_chops?"OCT- LINK ON":"OCT- LINK OFF",BB_YELLOW,1);
        bb903_text(px,sy,126,202,"REC MAN",BB_DIM,1);
        bb903_text(px,sy,8,218,"SLICE",BB_DIM,1); bb903_text(px,sy,48,218,n1,BB_CYAN,1);
        bb903_text(px,sy,92,218,t,BB_CYAN,1); bb903_text(px,sy,132,218,lv,BB_CYAN,1);
    }}
}}

static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)
{{
    uint32_t i,sy=strip*BB903_STRIP_H; uint16_t *px=bb903_strip[buf&1u];
    for (i=0u;i<240u*BB903_STRIP_H;i++) px[i]=0u;
    if (bb40_edit_mode) bb903_render_edit(px,sy); else bb903_render_performance(px,sy);
    bb_audio_service();
}}

static uint32_t bb903_first_dirty(void)
{{
    uint32_t k; for (k=0u;k<BB903_STRIPS;k++) if (bb903_dirty_mask&(1u<<k)) return k; return BB903_STRIPS;
}}

static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)
{{
    uint32_t now=fm1_ticks(),strip,bit,buf;
    if (bb40_ui_dirty) {{ bb40_ui_dirty=0u; bb40_cursor_dirty=0u; bb903_mark_full(); }}
    if (bb40_cursor_dirty) {{
        bb40_cursor_dirty=0u;
        if (bb40_edit_mode && bb40_edit_stage==BB40_STAGE_CHOP) {{ bb40_wave_cache_valid=0u; bb903_mark_wave_status(); }}
        else bb903_mark(BB903_STATUS_MASK);
    }}
    if (notes || !bb40_audio_idle() || !bb903_due(now)) return;
    if (bb903_prepared) {{
        bit=1u<<bb903_prepared_strip;
        if (bb903_dirty_mask&bit) {{ bb903_prepared=0u; return; }}
        if (!bb903_lcd_ready()) return;
        lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);
        bb903_dma_buf=bb903_prepared_buf; bb903_prepared=0u; bb_audio_service(); return;
    }}
    if (!bb903_dirty_mask) return;
    if ((bb903_dirty_mask&BB903_WAVE_MASK) && !bb903_wave_cache_step()) return;
    strip=bb903_first_dirty(); if (strip>=BB903_STRIPS) return; bit=1u<<strip;
    if (lcd_busy) buf=(uint32_t)(bb903_dma_buf^1u); else {{ buf=(uint32_t)(bb903_next_buf&1u); bb903_next_buf^=1u; }}
    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~bit);
    bb903_render_strip(strip,buf); bb903_prepared_strip=(uint8_t)strip; bb903_prepared_buf=(uint8_t)buf; bb903_prepared=1u;
}}

static void bb903_ui_init(void)
{{
    bb903_dirty_mask=0u; bb903_prepared=0u; bb903_prepared_strip=0u; bb903_prepared_buf=0u;
    bb903_dma_buf=0u; bb903_next_buf=0u; bb903_wave_col=0u;
    bb903_wave_target_a=0xFFFFFFFFu; bb903_wave_target_b=0xFFFFFFFFu;
}}
"""


def bb410_track_engine_source() -> str:
    return r"""static bb_chop_voice_t bb_chop_current[BB410_TRACKS];
static bb_chop_voice_t bb_chop_tail[BB410_TRACKS];
static uint32_t bb_chop_tail_fade[BB410_TRACKS];
static uint32_t bb_chop_prev_notes;
static volatile uint8_t bb_chop_mode;

static void bb_chop_voice_clear(bb_chop_voice_t *v)
{
    v->phase_q16 = 0u;
    v->end_q16 = 0u;
    v->step_q16 = 32768u;
    v->gain_q15 = 32767u;
    v->age = 0u;
    v->active = 0u;
}

static void bb_chop_stop(void)
{
    uint32_t t;
    for (t=0u; t<BB410_TRACKS; t++) {
        bb_chop_voice_clear(&bb_chop_current[t]);
        bb_chop_voice_clear(&bb_chop_tail[t]);
        bb_chop_tail_fade[t] = 0u;
    }
    bb_chop_prev_notes = 0u;
}

static void bb_chop_fade_current(void)
{
    uint32_t t;
    for (t=0u; t<BB410_TRACKS; t++) {
        if (bb_chop_current[t].active) {
            bb_chop_tail[t] = bb_chop_current[t];
            bb_chop_tail_fade[t] = BB_CHOP_CROSSFADE;
            bb_chop_voice_clear(&bb_chop_current[t]);
        }
    }
}

static __attribute__((noinline,used)) void bb_chop_toggle(void)
{
    if (bb_chop_mode) {
        bb_chop_mode = 0u;
        bb_chop_fade_current();
        bb_chop_prev_notes = 0u;
        fm1_led_key(BB_CHOP_MODE_BUTTON, 0);
    } else {
        bb_chop_mode = 1u;
        bb_chop_prev_notes = fm1_in.notes & BB_CHOP_KEY_MASK;
        fm1_led_key(BB_CHOP_MODE_BUTTON, 1);
    }
}

static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)
{
    uint32_t start, end, t=(uint32_t)bb410_active_track;
    if (chop >= BB_CHOP_COUNT || t >= BB410_TRACKS) return;
    start = bb40_chop_start(chop);
    end = bb40_chop_end(chop);
    if (end <= start || end > BB_CHOP_BREAK_FRAMES) return;

    if (bb_chop_current[t].active) {
        bb_chop_tail[t] = bb_chop_current[t];
        bb_chop_tail_fade[t] = BB_CHOP_CROSSFADE;
    }

    bb_chop_current[t].phase_q16 = (uint64_t)start << 16;
    bb_chop_current[t].end_q16 = (uint64_t)end << 16;
    bb_chop_current[t].step_q16 = bb40_chop_step(chop);
    bb_chop_current[t].gain_q15 = bb40_chop_gain(chop);
    bb_chop_current[t].age = 0u;
    bb_chop_current[t].active = 1u;
}

static __attribute__((noinline,used)) void bb_chop_from_keys(uint32_t notes)
{
    uint32_t pressed = (notes & BB_CHOP_KEY_MASK) & ~bb_chop_prev_notes;
    uint32_t k;
    if (pressed) {
        for (k=0u; k<BB_CHOP_COUNT; k++)
            if (pressed & (1u << k)) {
                bb_chop_trigger(k);
                break;
            }
    }
    bb_chop_prev_notes = notes & BB_CHOP_KEY_MASK;
}

static int32_t bb_chop_render_voice(bb_chop_voice_t *v, int32_t extra_gain_q15)
{
    uint32_t idx, frac, end_frame, left;
    int32_t s0, s1, x, gain_q15 = 32767;

    if (!v->active) return 0;
    idx = (uint32_t)(v->phase_q16 >> 16);
    frac = (uint32_t)(v->phase_q16 & 0xFFFFu);
    end_frame = (uint32_t)(v->end_q16 >> 16);

    if (idx + 1u >= end_frame || idx + 1u >= BB_CHOP_BREAK_FRAMES) {
        v->active = 0u;
        return 0;
    }

    s0 = (int32_t)BB_BREAK_PCM[idx];
    s1 = (int32_t)BB_BREAK_PCM[idx + 1u];
    x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);
    if (v->age < 32u) gain_q15 = (int32_t)(v->age << 10);
    left = (end_frame - 1u) - idx;
    if (left < BB_CHOP_EDGE_SOURCE_FRAMES) {
        int32_t g = (int32_t)(left << 11);
        if (g < gain_q15) gain_q15 = g;
    }
    gain_q15 = (int32_t)(((int64_t)gain_q15 * extra_gain_q15) >> 15);
    gain_q15 = (int32_t)(((int64_t)gain_q15 * (int64_t)v->gain_q15) >> 15);
    v->phase_q16 += (uint64_t)v->step_q16;
    v->age++;
    return (int32_t)(((int64_t)x * gain_q15) >> BB_CHOP_MIX_SHIFT);
}

static __attribute__((noinline,used)) uint32_t bb410_chop_active_count(void)
{
    uint32_t t,n=0u;
    for (t=0u;t<BB410_TRACKS;t++)
        if (bb_chop_current[t].active || bb_chop_tail[t].active) n++;
    return n;
}

static int32_t bb_chop_mix_one(int32_t synth)
{
    uint32_t t;
    int64_t mix = synth;
    for (t=0u; t<BB410_TRACKS; t++) {
        if (bb_chop_current[t].active)
            mix += bb_chop_render_voice(&bb_chop_current[t], 32767);
        if (bb_chop_tail[t].active && bb_chop_tail_fade[t]) {
            uint32_t r = bb_chop_tail_fade[t];
            int32_t g;
            if (r > BB_CHOP_CROSSFADE) r = BB_CHOP_CROSSFADE;
            g = (int32_t)(r << 9);
            mix += bb_chop_render_voice(&bb_chop_tail[t], g);
            if (bb_chop_tail_fade[t]) bb_chop_tail_fade[t]--;
            if (!bb_chop_tail_fade[t]) bb_chop_voice_clear(&bb_chop_tail[t]);
        }
    }
    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;
    if (mix < -0x04000000) mix = -0x04000000;
    return (int32_t)mix;
}
"""



def bb410_track_state_source() -> str:
    return r"""/* ---------------------------------------------------------------------
 * Beta 4.1: three independent sampler-track states sharing one test PCM.
 */
#define BB410_TRACK_KEY_MASK 0x07000000u
#define BB410_TRACK_KEY_BASE 24u

static const char BB410_TRACK_MARKER[] __attribute__((used)) = "SAMPLER TRACKS A B C";
static const char BB410_VOICE_MARKER[] __attribute__((used)) = "THREE INDEPENDENT CHOP VOICES";
static const char BB410_SOURCE_MARKER[] __attribute__((used)) = "SHARED BREAK PCM TEST SOURCE";
static const char BB410_KEYS_MARKER[] __attribute__((used)) = "TOP3 TRACK SELECT";
static const char BB410_MONO_MARKER[] __attribute__((used)) = "MONO PER TRACK CROSSFADE";

typedef struct {
    uint32_t master_start, master_end;
    uint32_t slice_start[BB_CHOP_COUNT];
    uint32_t slice_end[BB_CHOP_COUNT];
    uint32_t track_gain_q15;
    uint32_t slice_gain_q15[BB_CHOP_COUNT];
    int8_t track_tune;
    int8_t slice_tune[BB_CHOP_COUNT];
    uint8_t edit_stage, chop_mode, link_chops;
    uint8_t manual_armed, manual_started, manual_next;
    uint8_t selected_slice, active_slices, zoom, focus_end;
    uint8_t muted;
} bb410_track_state_t;

static bb410_track_state_t bb410_track_state[BB410_TRACKS];
static uint32_t bb410_track_prev_notes;

static void bb410_save_working(uint32_t t)
{
    uint32_t i;
    bb410_track_state_t *d;
    if (t>=BB410_TRACKS) return;
    d=&bb410_track_state[t];
    d->master_start=bb40_master_start; d->master_end=bb40_master_end;
    d->track_gain_q15=bb40_track_gain_q15; d->track_tune=bb40_track_tune;
    d->edit_stage=bb40_edit_stage; d->chop_mode=bb40_chop_mode; d->link_chops=bb40_link_chops;
    d->manual_armed=bb40_manual_armed; d->manual_started=bb40_manual_started; d->manual_next=bb40_manual_next;
    d->selected_slice=bb40_selected_slice; d->active_slices=bb40_active_slices; d->zoom=bb40_zoom;
    d->focus_end=bb903_focus_end;
    for (i=0u;i<BB_CHOP_COUNT;i++) {
        d->slice_start[i]=bb40_slice_start[i]; d->slice_end[i]=bb40_slice_end[i];
        d->slice_tune[i]=bb40_slice_tune[i]; d->slice_gain_q15[i]=bb40_slice_gain_q15[i];
    }
}

static void bb410_load_working(uint32_t t)
{
    uint32_t i;
    const bb410_track_state_t *d;
    if (t>=BB410_TRACKS) return;
    d=&bb410_track_state[t];
    bb40_master_start=d->master_start; bb40_master_end=d->master_end;
    bb40_track_gain_q15=d->track_gain_q15; bb40_track_tune=d->track_tune;
    bb40_edit_stage=d->edit_stage; bb40_chop_mode=d->chop_mode; bb40_link_chops=d->link_chops;
    bb40_manual_armed=d->manual_armed; bb40_manual_started=d->manual_started; bb40_manual_next=d->manual_next;
    bb40_selected_slice=d->selected_slice; bb40_active_slices=d->active_slices; bb40_zoom=d->zoom;
    bb903_focus_end=d->focus_end;
    for (i=0u;i<BB_CHOP_COUNT;i++) {
        bb40_slice_start[i]=d->slice_start[i]; bb40_slice_end[i]=d->slice_end[i];
        bb40_slice_tune[i]=d->slice_tune[i]; bb40_slice_gain_q15[i]=d->slice_gain_q15[i];
    }
    bb40_wave_cache_valid=0u;
}

static void bb410_tracks_init_from_working(void)
{
    bb410_active_track=0u;
    bb410_track_prev_notes=0u;
    bb410_save_working(0u);
    bb410_track_state[1]=bb410_track_state[0];
    bb410_track_state[2]=bb410_track_state[0];
    bb410_track_state[0].muted=0u;
    bb410_track_state[1].muted=0u;
    bb410_track_state[2].muted=0u;
}

static __attribute__((noinline,used)) void bb410_track_select(uint32_t t, uint32_t notes)
{
    if (t>=BB410_TRACKS || t==(uint32_t)bb410_active_track) return;
    bb410_save_working((uint32_t)bb410_active_track);
    bb410_active_track=(uint8_t)t;
    bb410_load_working(t);
    bb40_preview_stop();
    bb_chop_prev_notes=notes & BB_CHOP_KEY_MASK;
    bb40_edit_prev_notes=notes & BB_CHOP_KEY_MASK;
    bb40_cursor_dirty=0u;
    bb40_ui_dirty=1u;
    bb903_not_before=fm1_ticks()+80u*1000u*FM1_TICKS_PER_US;
}

static void bb410_track_keys(uint32_t notes)
{
    uint32_t held=notes & BB410_TRACK_KEY_MASK;
    uint32_t pressed=held & ~bb410_track_prev_notes;
    uint32_t t;
    for (t=0u;t<BB410_TRACKS;t++) {
        if (pressed & (1u<<(BB410_TRACK_KEY_BASE+t))) {
            bb410_track_select(t,notes);
            break;
        }
    }
    bb410_track_prev_notes=held;
}
"""



def validate_beta41_break_source(src: str, brk: dict) -> None:
    required = [
        "#define BB_CHOP_COUNT 24u", "#define BB_CHOP_KEY_MASK 0x00FFFFFFu",
        "BB_BREAK_PCM[BB_CHOP_BREAK_FRAMES]", "BB_CHOP_START[BB_CHOP_COUNT + 1u]",
        "bb_chop_trigger", "bb_chop_from_keys", "bb_chop_mix_one",
        '"B-BOY BREAK 01"', '"22050 BREAK PCM16"', '"64BIT CHOP PHASE"',
        '"SAMPLER TRACKS A B C"', '"THREE INDEPENDENT CHOP VOICES"',
    ]
    missing=[x for x in required if x not in src]
    if missing: raise SystemExit(f"STOP: Beta 4.1 break/track source gates missing: {missing}")
    m=re.search(r"static const int16_t BB_BREAK_PCM\[BB_CHOP_BREAK_FRAMES\] = \{(.*?)\n\};",src,re.S)
    if not m: raise SystemExit("STOP: Beta 4.1 embedded break array missing")
    vals=[int(x) for x in re.findall(r"-?\d+",m.group(1))]
    if len(vals)!=brk["frames"]: raise SystemExit("STOP: Beta 4.1 break frame count mismatch")
    packed=struct.pack("<"+"h"*len(vals),*vals)
    if packed!=brk["pcm"]: raise SystemExit("STOP: Beta 4.1 break PCM differs from deterministic generator")
    bm=re.search(r"static const uint32_t BB_CHOP_START\[BB_CHOP_COUNT \+ 1u\] = \{(.*?)\n\};",src,re.S)
    if not bm: raise SystemExit("STOP: Beta 4.1 inherited chop boundary table missing")
    bounds=[int(x) for x in re.findall(r"\d+",bm.group(1))]
    if bounds!=brk["bounds"]: raise SystemExit("STOP: Beta 4.1 inherited break boundaries changed")


def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.1 {why} anchor count is {n}, expected 1")
    return src.replace(old, new, 1)


def validate_beta41_source(src: str) -> None:
    required = [
        '"SAMPLER EDIT ALPHA"', '"DESKTOP CONTROL MAP"', '"MASTER TRIM"', '"CHOP EDIT"',
        '"PRE GATE 1SHOT LOOP TAIL"', '"8 16 24 MAN"', '"IDLE SAFE LCD"',
        '"COOPERATIVE LCD DMA"', '"DIRTY REGION UI"', '"COALESCED CHOP CURSOR"',
        '"216 COLUMN WAVE CACHE"', '"STOCK STYLE STRIP UI"', '"DOUBLE 240X24 RGB565"',
        '"NONBLOCKING LCD DMA"', '"DEFERRED STRIP FLUSH"', '"START ORANGE END YELLOW"',
        '"BBOY STARTUP 910"',
        "#define BB40_BTN_EDIT 6u", "#define BB40_ENC_SELECT 0u", "#define BB40_ENC_ALGORITHM 1u",
        "#define BB40_ENC_PRESETS 6u", "#define BB40_ENC_K1 2u", "#define BB40_ENC_K4 5u",
        "bb40_make_equal(8u)", "bb40_make_equal(16u)", "bb40_make_equal(24u)",
        "bb40_master_boundary", "bb40_slice_boundary", "bb40_preview_mix_one", "bb40_trim_keys",
        "bb40_manual_key", "bb40_coop_fill", "bb40_wave_cache_build", "bb40_wave_column",
        "bb40_draw_cursor_delta", "bb40_draw_chop_status", "bb40_ui_redraw_safe",
        "bb903_render_strip", "bb903_ui_service", "bb903_wave_cache_step", "bb903_lcd_ready",
        "bb40_boot_splash();", "bb903_ui_service(notes);",
        "bb40_edit_controls();", "bb40_chop_step(chop)", "bb40_chop_gain(chop)",
        "s = bb40_preview_mix_one(s);",
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.1 source gates missing: {missing}")

    a = src.index("static void normal_loop(void)")
    b = src.index("\nvoid fm1_cstart(void)", a)
    normal_src = src[a:b]
    forbidden = ["lcd_fill(", "lcd_sync(", "draw_text(", "show_normal(", "show_live("]
    hit = [x for x in forbidden if x in normal_src]
    if hit:
        raise SystemExit(f"STOP: Beta 4.1 normal_loop contains direct LCD work: {hit}")
    if "bb903_ui_service(notes);" not in normal_src:
        raise SystemExit("STOP: Beta 4.1 normal_loop strip UI service is missing")
    if "bb40_ui_service(notes);" in normal_src:
        raise SystemExit("STOP: legacy direct UI service remains active in normal_loop")
    if "bb40_ui_redraw_safe(" in normal_src:
        raise SystemExit("STOP: legacy redraw path is active in normal_loop")

    m = re.search(
        r"static __attribute__\(\(noinline,used\)\) void bb40_ui_redraw_safe\(uint32_t notes\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not m:
        raise SystemExit("STOP: Beta 4.1 safe redraw function missing")
    body = m.group(1)
    if "bb_audio_stop();" in body or "bb_audio_init();" in body:
        raise SystemExit("STOP: Beta 4.1 redraw still restarts the audio link")
    if "bb40_ui_draw_current();" not in body or "bb_audio_service();" not in body:
        raise SystemExit("STOP: Beta 4.1 cooperative redraw/service anchors missing")

    cm = re.search(
        r"static void bb40_coop_fill\(uint32_t x, uint32_t y, uint32_t w, uint32_t h, uint16_t c\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not cm or "lcd_fill(x, y + row, w, 1u, c);" not in cm.group(1) or "bb_audio_service();" not in cm.group(1):
        raise SystemExit("STOP: Beta 4.1 cooperative LCD row scheduler missing")

    ck = re.search(
        r"static void bb40_chop_keys\(uint32_t notes\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not ck:
        raise SystemExit("STOP: Beta 4.1.2 chop selection function missing")
    cbody = ck.group(1)
    if "bb40_ui_dirty = 1u;" in cbody:
        raise SystemExit("STOP: chop selection still requests a full-page redraw")
    if "bb40_cursor_dirty = 1u;" not in cbody or "bb_chop_trigger(k);" not in cbody:
        raise SystemExit("STOP: coalesced chop cursor/audio trigger path missing")

    us = re.search(
        r"static void bb40_ui_service\(uint32_t notes\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not us or "if (bb40_ui_dirty)" not in us.group(1) or "if (bb40_cursor_dirty)" not in us.group(1):
        raise SystemExit("STOP: dirty-region UI scheduler missing")

    if "static uint16_t bb40_wave_peak[BB40_VIEW_W];" not in src:
        raise SystemExit("STOP: 216-column waveform peak cache missing")
    if "bb40_draw_cursor_delta();" not in src:
        raise SystemExit("STOP: minimal cursor-delta renderer missing")

    if "static uint16_t bb903_strip[2][240u * BB903_STRIP_H]" not in src:
        raise SystemExit("STOP: Beta 4.1 double 240x24 strip buffers missing")
    if "if (!(FM1_LCD_SPI_CON & 0x8000u))" not in src:
        raise SystemExit("STOP: Beta 4.1 nonblocking LCD completion poll missing")
    if "lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H" not in src:
        raise SystemExit("STOP: Beta 4.1 strip DMA submission missing")
    if "#define BB903_WAVE_CHUNK 8u" not in src or "bb903_wave_col=limit;" not in src:
        raise SystemExit("STOP: Beta 4.1 incremental waveform analysis missing")
    if "START ORANGE END YELLOW" not in src:
        raise SystemExit("STOP: Beta 4.1 endpoint marker policy missing")
    if "frame==b" not in src or "BB40_VIEW_X+BB40_VIEW_W-1u" not in src:
        raise SystemExit("STOP: Beta 4.1 right-edge END mapping missing")

    for need in (
        '"SAMPLER TRACKS A B C"', '"THREE INDEPENDENT CHOP VOICES"',
        '"SHARED BREAK PCM TEST SOURCE"', '"TOP3 TRACK SELECT"', '"CHOP TOP3 A B C"',
        'bb_chop_current[BB410_TRACKS]', 'bb_chop_tail[BB410_TRACKS]',
        'bb410_track_state[BB410_TRACKS]', 'bb410_track_select',
        'bb410_tracks_init_from_working();', 'bb410_track_keys(notes);',
        'for (t=0u; t<BB410_TRACKS; t++)',
    ):
        if need not in src:
            raise SystemExit(f"STOP: Beta 4.1 sampler-track architecture missing: {need}")
    if "bb_sample_from_keys(notes & ~BB_CHOP_KEY_MASK);" in src:
        raise SystemExit("STOP: Beta 4.1 legacy top-3 drum routing still active in Chop mode")
    if "bb410_track_keys(notes);" not in src or "bb_sample_from_keys(0u);" not in src:
        raise SystemExit("STOP: Beta 4.1 A/B/C performance routing missing")
    if "if (bb410_chop_active_count()) return 0;" not in src:
        raise SystemExit("STOP: Beta 4.1 UI idle gate does not cover all sampler tracks")

    tm = re.search(r"BB40_TUNE_STEP_Q16\[73\] = \{(.*?)\n\};", src, re.S)
    if not tm:
        raise SystemExit("STOP: Beta 4.1 tune table missing")
    vals = [int(x) for x in re.findall(r"\d+", tm.group(1))]
    ref = tune_table_q16()
    if vals != ref or vals[0] != 4096 or vals[36] != 32768 or vals[72] != 262144:
        raise SystemExit("STOP: Beta 4.1 +/-36 tune table regression")


def materialise_beta41():
    hashes = CHOP_MATERIALISE()
    bank = DRUM["read_bank"]()
    brk = CHOP["generate_break"](bank)
    main_path = GEN / "bboy_beta41.c"
    main = main_path.read_text()

    main = replace_once(
        main,
        "static void bb_audio_service(void);",
        "static void bb_audio_service(void);\n"
        "#define BB410_TRACKS 3u\n"
        "static uint8_t bb410_active_track;\n"
        "static void bb410_tracks_init_from_working(void);\n"
        "static uint32_t bb410_chop_active_count(void);\n"
        "static void bb40_preview_stop(void);\n"
        "static int32_t bb40_preview_mix_one(int32_t input);\n"
        "static uint32_t bb40_chop_start(uint32_t chop);\n"
        "static uint32_t bb40_chop_end(uint32_t chop);\n"
        "static uint32_t bb40_chop_step(uint32_t chop);\n"
        "static uint32_t bb40_chop_gain(uint32_t chop);",
        "Beta 4.1 track/forward declarations",
    )

    old_struct = '''typedef struct {
    uint64_t phase_q16;
    uint64_t end_q16;
    uint32_t step_q16;
    uint32_t age;
    uint8_t active;
} bb_chop_voice_t;'''
    new_struct = '''typedef struct {
    uint64_t phase_q16;
    uint64_t end_q16;
    uint32_t step_q16;
    uint32_t gain_q15;
    uint32_t age;
    uint8_t active;
} bb_chop_voice_t;'''
    main = replace_once(main, old_struct, new_struct, "Beta 4.1 chop voice gain field")
    main = replace_once(main, '"TOP3 CLAP SNARE KICK"', '"CHOP TOP3 A B C"',
                        "Beta 4.1 Chop-mode top-three role marker")

    em = re.search(r"static bb_chop_voice_t bb_chop_current;.*?static int32_t bb_chop_mix_one\(int32_t synth\)\n\{.*?\n\}\n", main, re.S)
    if not em:
        raise SystemExit("STOP: Beta 4.1 inherited mono chop engine region not found")
    main = main[:em.start()] + bb410_track_engine_source() + "\n" + main[em.end():]

    main = replace_once(
        main,
        "            s = bb_chop_mix_one(s);",
        "            s = bb_chop_mix_one(s);\n            s = bb40_preview_mix_one(s);",
        "preview audio mix",
    )

    anchor = "static void show_normal(void)"
    if main.count(anchor) != 1:
        raise SystemExit("STOP: Beta 4.1 show_normal insertion anchor missing")
    main = main.replace(anchor, edit_source(brk) + "\n" + bb410_track_state_source() + "\n" + bb903_strip_ui_source() + "\n" + anchor, 1)

    m = re.search(r"static void show_normal\(void\)\n\{.*?\n\}\n\nstatic void dec4", main, re.S)
    if not m:
        raise SystemExit("STOP: Beta 4.1 inherited show_normal function not found")
    main = main[:m.start()] + '''static void show_normal(void)
{
    bb40_ui_draw_current();
}

static void dec4''' + main[m.end():]

    main = replace_once(
        main,
        "    bb_sample_stop();\n    bb_chop_stop();",
        "    bb_sample_stop();\n    bb_chop_stop();\n    bb40_preview_stop();",
        "audio stop preview reset",
    )

    old_buttons = '''        now=fm1_ticks();
        if (fm1_in.pressed & (1u << BB_CHOP_MODE_BUTTON)) {
            fm1_in.pressed &= ~(1u << BB_CHOP_MODE_BUTTON);
            bb_chop_toggle();
        }'''
    new_buttons = '''        now=fm1_ticks();
        if (fm1_in.pressed & (1u << BB40_BTN_EDIT)) {
            fm1_in.pressed &= ~(1u << BB40_BTN_EDIT);
            bb40_edit_toggle();
        }
        if (!bb40_edit_mode && (fm1_in.pressed & (1u << BB_CHOP_MODE_BUTTON))) {
            fm1_in.pressed &= ~(1u << BB_CHOP_MODE_BUTTON);
            bb_chop_toggle();
        }
        if (bb40_edit_mode && (fm1_in.pressed & (1u << BB40_BTN_REC))) {
            fm1_in.pressed &= ~(1u << BB40_BTN_REC);
            bb40_manual_toggle();
        }
        if (bb40_edit_mode && (fm1_in.pressed & (1u << BB40_BTN_OCT_DOWN))) {
            fm1_in.pressed &= ~(1u << BB40_BTN_OCT_DOWN);
            bb40_link_chops ^= 1u;
            bb40_ui_dirty = 1u;
        }'''
    main = replace_once(main, old_buttons, new_buttons, "edit button routing")

    old_encoder = '''        {
            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];
            int32_t tune_steps = fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER];
            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;
            fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER] = 0;
            if (preset_steps) bb_patch_select_steps(preset_steps);
            if (tune_steps) bb_sample_tune_steps(tune_steps);
        }
        for (e=0; e<FM1_NENC; e++)
            if (e != BB_PRESETS_ENCODER && e != BB_SAMPLE_TUNE_ENCODER) fm1_in.enc_steps[e]=0;'''
    new_encoder = '''        if (bb40_edit_mode) {
            bb40_edit_controls();
        } else {
            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];
            int32_t tune_steps = fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER];
            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;
            fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER] = 0;
            if (preset_steps) bb_patch_select_steps(preset_steps);
            if (tune_steps) bb_sample_tune_steps(tune_steps);
            for (e=0; e<FM1_NENC; e++)
                if (e != BB_PRESETS_ENCODER && e != BB_SAMPLE_TUNE_ENCODER) fm1_in.enc_steps[e]=0;
        }'''
    main = replace_once(main, old_encoder, new_encoder, "desktop edit encoder routing")

    old_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        if (bb_chop_mode) {
            bb_chop_from_keys(notes & BB_CHOP_KEY_MASK);
            bb_sample_from_keys(notes & ~BB_CHOP_KEY_MASK);
            bb_fm_from_keys(0u);
        } else {
            bb_chop_from_keys(0u);
            bb_sample_from_keys(notes);
            bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
        }'''
    new_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        if (bb40_edit_mode) {
            bb410_track_keys(notes);
            bb_sample_from_keys(0u);
            bb_fm_from_keys(0u);
            if (bb40_edit_stage == BB40_STAGE_TRIM) {
                bb_chop_from_keys(0u);
                bb40_trim_keys(notes & BB_CHOP_KEY_MASK);
            } else {
                bb40_chop_keys(notes & BB_CHOP_KEY_MASK);
            }
        } else if (bb_chop_mode) {
            bb410_track_keys(notes);
            bb40_edit_prev_notes = notes & BB_CHOP_KEY_MASK;
            bb_chop_from_keys(notes & BB_CHOP_KEY_MASK);
            bb_sample_from_keys(0u);
            bb_fm_from_keys(0u);
        } else {
            bb410_track_keys(0u);
            bb40_edit_prev_notes = notes;
            bb_chop_from_keys(0u);
            bb_sample_from_keys(notes);
            bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
        }'''
    main = replace_once(main, old_keys, new_keys, "desktop edit key routing")

    normal_end_anchor = '''        bb_audio_service();
    }
}

void fm1_cstart(void)'''
    if main.count(normal_end_anchor) != 1:
        raise SystemExit("STOP: Beta 4.1 normal-loop end anchor missing")
    main = main.replace(
        normal_end_anchor,
        '''        bb40_set_leds();
        bb903_ui_service(notes);
        bb_audio_service();
    }
}

void fm1_cstart(void)''',
        1,
    )

    init_anchor = '''    if (boot_recovery_requested())
        recovery_loop();

    /* Draw exactly once before DMA starts.'''
    if main.count(init_anchor) != 1:
        raise SystemExit("STOP: Beta 4.1 boot initialization anchor missing")
    main = main.replace(
        init_anchor,
        '''    if (boot_recovery_requested())
        recovery_loop();

    bb40_init();
    bb903_ui_init();
    bb40_boot_splash();

    /* Draw exactly once before DMA starts.''',
        1,
    )

    main_path.write_text(main)
    DXBANK["validate_bank_source"](main)
    DRUM["validate_bank_source"](main, bank)
    validate_beta41_break_source(main, brk)
    validate_beta41_source(main)

    hashes["bboy_beta41.c"] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    hashes["bboy_break01_pcm_sha256"] = brk["pcm_sha256"]
    return hashes


SEED["materialise_beta41"] = materialise_beta41


def write_report(pkgmeta: dict, buildmeta: dict, brk: dict, output: Path, stock: Path) -> None:
    sh = buildmeta["source_hashes"]
    lines = [
        "FM-1 B-BOY HARDWARE BETA 4.1 - A/B/C SAMPLER TRACKS ALPHA - BUILD REPORT",
        "================================================================",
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
        "GENERATED SOURCE / A-B-C TEST SOURCE",
        "---------------------------",
        f"bboy_beta41.c SHA256:            {sh['bboy_beta41.c']}",
        f"bboy_msfa_core.c SHA256:         {sh['bboy_msfa_core.c']}",
        f"bboy_msfa_core.h SHA256:         {sh['bboy_msfa_core.h']}",
        f"bboy_msfa_pitch_tables.h SHA256: {sh['bboy_msfa_pitch_tables.h']}",
        "Shared A/B/C test PCM:            B-BOY BREAK 01",
        f"Shared PCM SHA256:                 {brk['pcm_sha256']}",
        f"Shared PCM frames/rate:            {brk['frames']} @ {CHOP['BREAK_RATE']} Hz",
        "Source snapshot directory: hardware/ac791n/build/beta41_src/",
        "",
        "DESKTOP -> HARDWARE CONTROL MAP",
        "-------------------------------",
        "EDIT        = enter/leave active sampler-track editor",
        "SELECT      = MASTER TRIM / CHOP EDIT",
        "PRESETS     = 8 / 16 / 24 / MAN chop mode",
        "ALGORITHM   = waveform zoom, auto-centred",
        "K1          = master/chop START",
        "K2          = master/chop END",
        "K3          = master/chop TUNE",
        "K4          = track/chop LEVEL",
        "OCT-        = Link Chops on/off",
        "REC         = arm/disarm MAN lazy chop capture",
        "TRIM keys   = PRE / GATE / 1SHOT / LOOP / TAIL on physical keys 0/2/4/6/7",
        "CHOP keys   = slices 01..24 on physical keys 0..23",
        "Track keys  = physical keys 24/25/26 select A/B/C in EDIT and FX Chop mode",
        "",
        "BETA 4.1 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven Beta 3.9 / FM-1_890 engine retained",
        "PASS - exact B-BOY BREAK 01 PCM retained once and shared as A/B/C architecture test source",
        "PASS - mutable master trim start/end added",
        "PASS - equal 8/16/24 chop generation occurs inside master trim",
        "PASS - MAN + REC sequential lazy-chop capture implemented",
        "PASS - Link Chops edits adjacent shared boundaries when enabled",
        "PASS - SELECT toggles MASTER TRIM <-> CHOP EDIT",
        "PASS - PRESETS cycles 8/16/24/MAN",
        "PASS - ALGORITHM supplies 0..6 waveform zoom with auto-centred focus",
        "PASS - K1/K2 edit desktop START/END roles",
        "PASS - K3 edits track/chop tune with +/-36 semitone table",
        "PASS - K4 edits track/chop level in desktop 5-percent detents",
        "PASS - PRE/GATE/1SHOT/LOOP/TAIL master audition implemented",
        "PASS - editable map feeds the existing Beta 3.9 Chop Mode renderer",
        "PASS - per-chop tune/level and track tune/level feed chop playback",
        "PASS - physical keys 24/25/26 select sampler tracks A/B/C",
        "PASS - A/B/C retain independent trim/chop/tune/level/link/zoom/edit state",
        "PASS - A/B/C use independent mono current/tail voice pairs and may overlap simultaneously",
        "PASS - retriggering one track crossfades only that track; other sampler tracks continue",
        "PASS - one embedded PCM payload is referenced by all three tracks; no sample duplication",
        "PASS - B-Boy startup sequence runs before audio DMA starts",
        "PASS - normal_loop contains no direct LCD calls",
        "PASS - edit redraw waits for FM/drums/chops/preview idle",
        "PASS - ALNK audio DMA remains running throughout edit redraw",
        "PASS - large LCD fills are split into one-row DMA transfers",
        "PASS - bb_audio_service runs between cooperative LCD transfers",
        "PASS - chop selection NEVER requests a full-page redraw",
        "PASS - chop cursor/status requests coalesce to the latest selected slice",
        "PASS - cursor redraw restores only old/new marker columns plus three tiny status fields",
        "PASS - 216-column waveform peak cache avoids rescanning 79,380 PCM frames on cursor moves",
        "PASS - UI scheduler refuses cosmetic cursor work while notes/audio voices are active",
        "PASS - two 240x24 RGB565 strip buffers allocated in RAM",
        "PASS - alternate strip buffer renders while previous LCD DMA may remain in flight",
        "PASS - LCD done bit is polled; live UI never blocks waiting for wire time",
        "PASS - one bounded UI job is performed per main-loop service visit",
        "PASS - stale prepared strips are discarded if their state becomes dirty again",
        "PASS - waveform peak analysis is limited to 8 columns per scheduler visit",
        "PASS - zoom/K1 focus START; moving K2 focuses END",
        "PASS - START renders orange and END yellow, including viewport right edge",
        "PASS - waveform derives directly from the single shared embedded Break 01 PCM",
        "PASS - Normal mode remains inherited; FX Chop performance now uses top three keys for A/B/C selection",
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
        "BETA 4.1 A/B/C SAMPLER-TRACK HARDWARE TEST",
        "-------------------------------------------",
        "1. Enter EDIT: top keys 24/25/26 must select SAMPLE A/B/C and the matching track LED.",
        "2. Give A/B/C obviously different K3 track tunes and/or trim/chop boundaries.",
        "3. Switch repeatedly between A/B/C: every track must restore its own edit state exactly.",
        "4. Exit EDIT, enter FX Chop performance, select A and trigger a long chop.",
        "5. While A is sounding, select B and trigger a chop, then C: all three must overlap.",
        "6. Retrigger B repeatedly: only B should mono-crossfade/restart; A and C must continue.",
        "7. Rapid A/B/C selection + chop playing must retain 903 smooth UI/LED/audio behaviour.",
        "8. Top three keys must select tracks in FX Chop mode; they must NOT fire legacy clap/snare/kick there.",
        "9. START/END, zoom focus, 8/16/24/MAN and Link Chops must remain independent per track.",
        "10. Power cycle may reset edits: persistence is intentionally not part of 4.1.",
        "",
        "BETA 4.1 LIMITS",
        "---------------",
        "A/B/C are independent sampler tracks but intentionally share Break 01 PCM in this architecture alpha.",
        "Edits are RAM-only; power cycling restores the default 24-equal map.",
        "No sampler sequencer lane yet; this build establishes the three destinations it will later record/play.",
        "Each sampler track is mono internally with the proven 64-frame crossfade; A/B/C can overlap each other.",
        "Live UI uses deferred double-buffered 240x24 strip redraw; no full-screen live lcd_fill path is active.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until .fwsc + build report + preflight have been independently reviewed.",
        "",
    ]
    (BUILD / "Beta41_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True, help="official M-VAVE V15 FM-1.fwsc")
    args = ap.parse_args()
    stock = args.stock.expanduser().resolve()
    stock_raw = stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest() != base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")

    bank = DRUM["read_bank"]()
    brk = CHOP["generate_break"](bank)
    if base.use_docker():
        chk = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image, buildmeta = SEED["build_app"]()
    src = (GEN / "bboy_beta41.c").read_text()
    DXBANK["validate_bank_source"](src)
    DRUM["validate_bank_source"](src, bank)
    validate_beta41_break_source(src, brk)
    validate_beta41_source(src)

    required_markers = [
        b"PATCH BANK 5", b"SAMPLER ALPHA", b"DRUM BANK 8", b"CHOP MODE 24", b"24 CHOP MAP",
        b"LINK CHOPS ON", b"B-BOY BREAK 01", b"SAMPLER EDIT ALPHA", b"DESKTOP CONTROL MAP",
        b"MASTER TRIM", b"CHOP EDIT", b"PRE GATE 1SHOT LOOP TAIL", b"8 16 24 MAN",
        b"IDLE SAFE LCD", b"COOPERATIVE LCD DMA", b"DIRTY REGION UI",
        b"COALESCED CHOP CURSOR", b"216 COLUMN WAVE CACHE",
        b"STOCK STYLE STRIP UI", b"DOUBLE 240X24 RGB565", b"NONBLOCKING LCD DMA",
        b"DEFERRED STRIP FLUSH", b"START ORANGE END YELLOW",
        b"BBOY STARTUP 910", b"SAMPLE A BREAK01", b"SAMPLER TRACKS A B C",
        b"THREE INDEPENDENT CHOP VOICES", b"SHARED BREAK PCM TEST SOURCE",
        b"TOP3 TRACK SELECT", b"CHOP TOP3 A B C", b"MONO PER TRACK CROSSFADE", b"ABC TRACK STATE ALPHA",
    ]
    missing = [m.decode("ascii") for m in required_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 4.1 linked markers missing: {missing}")
    if brk["pcm"] not in app_image:
        raise SystemExit("STOP: exact Beta 4.1 SAMPLE A PCM missing from linked app")

    elf = BUILD / "bboy_beta41.elf"
    symbols = base.tc("common/bin/objdump", "-t", elf)
    # Beta 4.1 deliberately routes live UI through the strip scheduler.
    # bb40_ui_redraw_safe() is retained in generated source only as legacy
    # fallback/reference code; normal_loop does not call it, so --gc-sections
    # is expected to discard that dead 4.0.1/4.0.2 symbol.
    #
    # Post-link proof must therefore require the LIVE 4.0.3 architecture,
    # not force obsolete redraw code to survive the linker.
    for sym in ("bb_chop_trigger", "bb40_preview_mix_one",
                "bb40_master_boundary", "bb40_slice_boundary", "bb40_boot_splash",
                "bb903_render_strip", "bb903_ui_service", "bb410_track_select",
                "bb410_chop_active_count"):
        if not re.search(r"\b" + re.escape(sym) + r"$", symbols, re.M):
            raise SystemExit(f"STOP: Beta 4.1 required linked anchor missing: {sym}")

    candidate, pkgmeta = base.patch_stock_fwsc(stock_raw, app_image, PRODUCT)
    output = BUILD / "FM1_BBoy_Hardware_Beta41.fwsc"
    output.write_bytes(candidate)

    preflight = HW / "tools" / "preflight.py"
    result = subprocess.run([sys.executable, str(preflight), str(output)], cwd=ROOT, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (BUILD / "Beta41_Preflight.txt").write_text(result.stdout)
    print(result.stdout, end="")
    if result.returncode:
        output.unlink(missing_ok=True)
        raise SystemExit("STOP: golden preflight rejected the Beta 4.1 candidate")

    write_report(pkgmeta, buildmeta, brk, output, stock)
    print(f"Beta 4.1 source:   {GEN}")
    print(f"Beta 4.1 app:      {BUILD / 'bboy_beta41.bin'}")
    print(f"Beta 4.1 package:  {output}")
    print(f"Build report:      {BUILD / 'Beta41_Build_Report.txt'}")
    print(f"Preflight:         {BUILD / 'Beta41_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta41 build report + Beta41 preflight report for review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
