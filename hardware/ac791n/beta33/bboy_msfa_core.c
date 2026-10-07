/* SPDX-License-Identifier: Apache-2.0
 *
 * FM-1 B-Boy Edition - compact C port of the low-level Google msfa DX7 core.
 *
 * This file is a C translation/adaptation of the algorithm routing, operator
 * kernel, envelope, sine/exp2 lookup, standard-tuning and frequency lookup
 * behavior in Google's music-synthesizer-for-android (msfa), as carried by
 * Dexed. It is intentionally limited to the features needed by Hardware Beta 3:
 * one voice, a 155-byte VCED patch, standard tuning, ratio/fixed oscillators,
 * operator EGs, 32 DX7 algorithms, feedback, velocity/rate/key scaling.
 *
 * Beta 3's built-in Dexed INIT VOICE has neutral pitch EG and zero LFO depth,
 * so LFO and pitch-EG code are intentionally not part of this first bring-up.
 * See MSFA_PROVENANCE.md for source commit and licensing details.
 */
#include <stdint.h>
#include "bboy_msfa_core.h"
#include "bboy_msfa_tables.h"

#define BB_OUT_BUS_ONE  (1u << 0)
#define BB_OUT_BUS_TWO  (1u << 1)
#define BB_OUT_BUS_ADD  (1u << 2)
#define BB_IN_BUS_ONE   (1u << 4)
#define BB_IN_BUS_TWO   (1u << 5)
#define BB_FB_IN        (1u << 6)
#define BB_FB_OUT       (1u << 7)
#define BB_LEVEL_THRESH 1120
#define BB_FEEDBACK_BITDEPTH 8

static int32_t bb_bus1[BB_MSFA_N];
static int32_t bb_bus2[BB_MSFA_N];

/* Exact 32-algorithm routing table used by msfa FmCore. */
static const uint8_t BB_ALGORITHMS[32][6] = {
    {0xc1,0x11,0x11,0x14,0x01,0x14}, {0x01,0x11,0x11,0x14,0xc1,0x14},
    {0xc1,0x11,0x14,0x01,0x11,0x14}, {0xc1,0x11,0x94,0x01,0x11,0x14},
    {0xc1,0x14,0x01,0x14,0x01,0x14}, {0xc1,0x94,0x01,0x14,0x01,0x14},
    {0xc1,0x11,0x05,0x14,0x01,0x14}, {0x01,0x11,0xc5,0x14,0x01,0x14},
    {0x01,0x11,0x05,0x14,0xc1,0x14}, {0x01,0x05,0x14,0xc1,0x11,0x14},
    {0xc1,0x05,0x14,0x01,0x11,0x14}, {0x01,0x05,0x05,0x14,0xc1,0x14},
    {0xc1,0x05,0x05,0x14,0x01,0x14}, {0xc1,0x05,0x11,0x14,0x01,0x14},
    {0x01,0x05,0x11,0x14,0xc1,0x14}, {0xc1,0x11,0x02,0x25,0x05,0x14},
    {0x01,0x11,0x02,0x25,0xc5,0x14}, {0x01,0x11,0x11,0xc5,0x05,0x14},
    {0xc1,0x14,0x14,0x01,0x11,0x14}, {0x01,0x05,0x14,0xc1,0x14,0x14},
    {0x01,0x14,0x14,0xc1,0x14,0x14}, {0xc1,0x14,0x14,0x14,0x01,0x14},
    {0xc1,0x14,0x14,0x01,0x14,0x04}, {0xc1,0x14,0x14,0x14,0x04,0x04},
    {0xc1,0x14,0x14,0x04,0x04,0x04}, {0xc1,0x05,0x14,0x01,0x14,0x04},
    {0x01,0x05,0x14,0xc1,0x14,0x04}, {0x04,0xc1,0x11,0x14,0x01,0x14},
    {0xc1,0x14,0x01,0x14,0x04,0x04}, {0x04,0xc1,0x11,0x14,0x04,0x04},
    {0xc1,0x14,0x04,0x04,0x04,0x04}, {0xc4,0x04,0x04,0x04,0x04,0x04}
};

static const int32_t BB_COARSEMUL[32] = {
    -16777216,0,16777216,26591258,33554432,38955489,43368474,47099600,
    50331648,53182516,55732705,58039632,60145690,62083076,63876816,
    65546747,67108864,68576247,69959732,71268397,72509921,73690858,
    74816848,75892776,76922906,77910978,78860292,79773775,80654032,
    81503396,82323963,83117622
};

static const uint8_t BB_VELOCITY_DATA[64] = {
    0,70,86,97,106,114,121,126,132,138,142,148,152,156,160,163,
    166,170,173,174,178,181,184,186,189,190,194,196,198,200,202,205,
    206,209,211,214,216,218,220,222,224,225,227,229,230,232,233,235,
    237,238,240,241,242,243,244,246,246,248,249,250,251,252,253,254
};

static const uint8_t BB_EXP_SCALE_DATA[33] = {
    0,1,2,3,4,5,6,7,8,9,11,14,16,19,23,27,33,39,47,56,66,80,94,110,
    126,142,158,174,190,206,222,238,250
};

static const int BB_LEVEL_LUT[20] = {
    0,5,9,13,17,20,23,25,27,29,31,33,35,37,39,41,42,43,45,46
};

static const int BB_STATICS[77] = {
    1764000,1764000,1411200,1411200,1190700,1014300,992250,882000,
    705600,705600,584325,507150,502740,441000,418950,352800,308700,
    286650,253575,220500,220500,176400,145530,145530,125685,110250,
    110250,88200,88200,74970,61740,61740,55125,48510,44100,37485,
    31311,30870,27562,27562,22050,18522,17640,15435,14112,13230,
    11025,9261,9261,7717,6615,6615,5512,5512,4410,3969,3969,3439,
    2866,2690,2249,1984,1896,1808,1411,1367,1234,1146,926,837,837,
    705,573,573,529,441,441
};

static int bb_min_i(int a, int b) { return a < b ? a : b; }
static int bb_max_i(int a, int b) { return a > b ? a : b; }

static int32_t bb_sin_lookup(int32_t phase)
{
    const int shift = 24 - BB_MSFA_SIN_LG_N;
    int lowbits = phase & ((1 << shift) - 1);
    int phase_int = (phase >> (shift - 1)) & ((1024 - 1) << 1);
    int32_t dy = BB_MSFA_SIN_TAB[phase_int];
    int32_t y0 = BB_MSFA_SIN_TAB[phase_int + 1];
    return y0 + (int32_t)(((int64_t)dy * (int64_t)lowbits) >> shift);
}

static int32_t bb_exp2_lookup(int32_t x)
{
    const int shift = 24 - BB_MSFA_EXP2_LG_N;
    int lowbits = x & ((1 << shift) - 1);
    int x_int = (x >> (shift - 1)) & ((1024 - 1) << 1);
    int32_t dy = BB_MSFA_EXP2_TAB[x_int];
    int32_t y0 = BB_MSFA_EXP2_TAB[x_int + 1];
    int32_t y = y0 + (int32_t)(((int64_t)dy * (int64_t)lowbits) >> shift);
    int sh = 6 - (x >> 24);
    if (sh <= 0) return y << (-sh);
    if (sh >= 31) return 0;
    return y >> sh;
}

static int32_t bb_freq_lookup(int32_t logfreq)
{
    const int sample_shift = 24 - BB_MSFA_FREQ_LG_N;
    int ix = (logfreq & 0x00ffffff) >> sample_shift;
    int32_t y0 = BB_MSFA_FREQ_TAB[ix];
    int32_t y1 = BB_MSFA_FREQ_TAB[ix + 1];
    int lowbits = logfreq & ((1 << sample_shift) - 1);
    int32_t y = y0 + (int32_t)(((int64_t)(y1 - y0) * lowbits) >> sample_shift);
    int hibits = logfreq >> 24;
    int sh = 20 - hibits;
    if (sh <= 0) return y << (-sh);
    if (sh >= 31) return 0;
    return y >> sh;
}

static int bb_scale_outlevel(int outlevel)
{
    return outlevel >= 20 ? 28 + outlevel : BB_LEVEL_LUT[outlevel];
}

static int bb_scale_velocity(int velocity, int sensitivity)
{
    int clamped = bb_max_i(0, bb_min_i(127, velocity));
    int vel_value = BB_VELOCITY_DATA[clamped >> 1] - 239;
    return ((sensitivity * vel_value + 7) >> 3) << 4;
}

static int bb_scale_rate(int midinote, int sensitivity)
{
    int x = bb_min_i(31, bb_max_i(0, midinote / 3 - 7));
    return (sensitivity * x) >> 3;
}

static int bb_scale_curve(int group, int depth, int curve)
{
    int scale;
    if (curve == 0 || curve == 3) {
        scale = (group * depth * 329) >> 12;
    } else {
        int raw = BB_EXP_SCALE_DATA[bb_min_i(group, 32)];
        scale = (raw * depth * 329) >> 15;
    }
    return curve < 2 ? -scale : scale;
}

static int bb_scale_level(int midinote, int break_pt, int left_depth, int right_depth,
                          int left_curve, int right_curve)
{
    int offset = midinote - break_pt - 17;
    if (offset >= 0) return bb_scale_curve((offset + 1) / 3, right_depth, right_curve);
    return bb_scale_curve(-(offset - 1) / 3, left_depth, left_curve);
}

static void bb_env_advance(bb_msfa_env_t *e, int newix)
{
    e->ix = (uint8_t)newix;
    if (newix < 4) {
        int newlevel = e->levels[newix];
        int actuallevel = bb_scale_outlevel(newlevel) >> 1;
        int qrate, staticrate;
        actuallevel = (actuallevel << 6) + e->outlevel - 4256;
        if (actuallevel < 16) actuallevel = 16;
        e->targetlevel = actuallevel << 16;
        e->rising = e->targetlevel > e->level;

        qrate = (e->rates[newix] * 41) >> 6;
        qrate += e->rate_scaling;
        if (qrate > 63) qrate = 63;
        if (e->targetlevel == e->level || (newix == 0 && newlevel == 0)) {
            staticrate = e->rates[newix] + e->rate_scaling;
            if (staticrate > 99) staticrate = 99;
            e->staticcount = staticrate < 77 ? BB_STATICS[staticrate] : 20 * (99 - staticrate);
            if (staticrate < 77 && newix == 0 && newlevel == 0) e->staticcount /= 20;
        } else {
            e->staticcount = 0;
        }
        e->inc = (4 + (qrate & 3)) << (2 + BB_MSFA_LG_N + (qrate >> 2));
    }
}

static void bb_env_init(bb_msfa_env_t *e, const int rates[4], const int levels[4], int ol, int rate_scaling)
{
    int i;
    e->initialised = 1;
    for (i = 0; i < 4; i++) { e->rates[i] = rates[i]; e->levels[i] = levels[i]; }
    e->outlevel = ol;
    e->rate_scaling = rate_scaling;
    e->level = 0;
    e->down = 1;
    e->staticcount = 0;
    bb_env_advance(e, 0);
}

static int32_t bb_env_getsample(bb_msfa_env_t *e)
{
    if (e->staticcount) {
        e->staticcount -= BB_MSFA_N;
        if (e->staticcount <= 0) { e->staticcount = 0; bb_env_advance(e, e->ix + 1); }
    }
    if (e->ix < 3 || ((e->ix < 4) && !e->down)) {
        if (e->staticcount) {
            ;
        } else if (e->rising) {
            const int jumptarget = 1716;
            if (e->level < (jumptarget << 16)) e->level = jumptarget << 16;
            e->level += (((17 << 24) - e->level) >> 24) * e->inc;
            if (e->level >= e->targetlevel) { e->level = e->targetlevel; bb_env_advance(e, e->ix + 1); }
        } else {
            e->level -= e->inc;
            if (e->level <= e->targetlevel) { e->level = e->targetlevel; bb_env_advance(e, e->ix + 1); }
        }
    }
    return e->level;
}

static void bb_env_keydown(bb_msfa_env_t *e, uint8_t down)
{
    if (e->down != down) { e->down = down; bb_env_advance(e, down ? 0 : 3); }
}

static uint8_t bb_env_active(const bb_msfa_env_t *e)
{
    return (uint8_t)(e->initialised && (e->ix < 4 || e->levels[3] > 0));
}

/* msfa gain interpolation must be signed. BB_MSFA_N is intentionally an
 * unsigned size constant; without this explicit signed cast, a falling gain
 * wraps through unsigned arithmetic and becomes a huge positive ramp exactly
 * at note release. Keep this helper visible as a post-link regression anchor. */
__attribute__((noinline,used)) int32_t bb_msfa_gain_step(int32_t gain1, int32_t gain2)
{
    return (gain2 - gain1 + (int32_t)(BB_MSFA_N >> 1)) >> BB_MSFA_LG_N;
}

static int32_t bb_phase_add(int32_t phase, int32_t delta)
{
    return (int32_t)((uint32_t)phase + (uint32_t)delta);
}

static void bb_kernel(int32_t *output, const int32_t *input, int32_t phase0, int32_t freq,
                      int32_t gain1, int32_t gain2, uint8_t add)
{
    int32_t dgain = bb_msfa_gain_step(gain1, gain2);
    int32_t gain = gain1, phase = phase0;
    uint32_t i;
    for (i = 0; i < BB_MSFA_N; i++) {
        int32_t y, y1;
        gain += dgain;
        y = bb_sin_lookup(phase + input[i]);
        y1 = (int32_t)(((int64_t)y * gain) >> 24);
        if (add) output[i] += y1; else output[i] = y1;
        phase = bb_phase_add(phase, freq);
    }
}

static void bb_kernel_pure(int32_t *output, int32_t phase0, int32_t freq,
                           int32_t gain1, int32_t gain2, uint8_t add)
{
    int32_t dgain = bb_msfa_gain_step(gain1, gain2);
    int32_t gain = gain1, phase = phase0;
    uint32_t i;
    for (i = 0; i < BB_MSFA_N; i++) {
        int32_t y, y1;
        gain += dgain;
        y = bb_sin_lookup(phase);
        y1 = (int32_t)(((int64_t)y * gain) >> 24);
        if (add) output[i] += y1; else output[i] = y1;
        phase = bb_phase_add(phase, freq);
    }
}

static void bb_kernel_fb(int32_t *output, int32_t phase0, int32_t freq,
                         int32_t gain1, int32_t gain2, int32_t fb_buf[2],
                         int fb_shift, uint8_t add)
{
    int32_t dgain = bb_msfa_gain_step(gain1, gain2);
    int32_t gain = gain1, phase = phase0, y0 = fb_buf[0], y = fb_buf[1];
    uint32_t i;
    for (i = 0; i < BB_MSFA_N; i++) {
        int32_t scaled_fb;
        gain += dgain;
        scaled_fb = (y0 + y) >> (fb_shift + 1);
        y0 = y;
        y = bb_sin_lookup(phase + scaled_fb);
        y = (int32_t)(((int64_t)y * gain) >> 24);
        if (add) output[i] += y; else output[i] = y;
        phase = bb_phase_add(phase, freq);
    }
    fb_buf[0] = y0; fb_buf[1] = y;
}

static void bb_core_render(int32_t output[BB_MSFA_N], bb_msfa_op_t p[6], uint8_t algorithm,
                           int32_t fb_buf[2], int feedback_shift)
{
    uint8_t has[3] = {1,0,0};
    uint32_t op;
    const uint8_t *alg = BB_ALGORITHMS[algorithm & 31u];
    for (op = 0; op < 6u; op++) {
        int flags = alg[op];
        uint8_t add = (uint8_t)((flags & BB_OUT_BUS_ADD) != 0);
        int inbus = (flags >> 4) & 3;
        int outbus = flags & 3;
        int32_t *outptr = outbus == 0 ? output : (outbus == 1 ? bb_bus1 : bb_bus2);
        int32_t gain1 = p[op].gain_out;
        int32_t gain2 = bb_exp2_lookup(p[op].level_in - (14 * (1 << 24)));
        p[op].gain_out = gain2;
        if (gain1 >= BB_LEVEL_THRESH || gain2 >= BB_LEVEL_THRESH) {
            if (!has[outbus]) add = 0;
            if (inbus == 0 || !has[inbus]) {
                if ((flags & 0xc0) == 0xc0 && feedback_shift < 16)
                    bb_kernel_fb(outptr,p[op].phase,p[op].freq,gain1,gain2,fb_buf,feedback_shift,add);
                else
                    bb_kernel_pure(outptr,p[op].phase,p[op].freq,gain1,gain2,add);
            } else {
                bb_kernel(outptr, inbus == 1 ? bb_bus1 : bb_bus2,
                          p[op].phase,p[op].freq,gain1,gain2,add);
            }
            has[outbus] = 1;
        } else if (!add) {
            has[outbus] = 0;
        }
        p[op].phase = (int32_t)((uint32_t)p[op].phase + ((uint32_t)p[op].freq << BB_MSFA_LG_N));
    }
}

__attribute__((noinline)) uint8_t bb_msfa_algorithm_is_carrier(uint8_t algorithm, uint8_t op)
{
    if (algorithm >= 32u || op >= 6u) return 0;
    return (uint8_t)((BB_ALGORITHMS[algorithm][op] & BB_OUT_BUS_ADD) != 0);
}

static int32_t bb_standard_logfreq(uint8_t midi_note)
{
    const int32_t base = 50857777;
    const int32_t step = (1 << 24) / 12;
    return base + step * (int32_t)midi_note;
}

static int32_t bb_osc_logfreq(uint8_t midi_note, int mode, int coarse, int fine, int detune)
{
    int32_t logfreq;
    if (mode == 0) {
        /* For Beta 3 INIT VOICE detune is exactly 7, so the measured DX7
           detune correction is mathematically zero and requires no libm. */
        logfreq = bb_standard_logfreq(midi_note);
        logfreq += BB_COARSEMUL[coarse & 31];
        /* INIT VOICE fine == 0. Future patches will add the exact log1p term. */
        if (fine != 0) {
            /* Safe fixed-point approximation for future diagnostic use only;
               Beta 3's frozen patch never enters this branch. */
            int32_t f = fine;
            logfreq += (f * 241000); /* close to 24,204,406*ln(1+.01*f) for small f */
        }
        if (detune != 7) {
            /* Beta 3 frozen patch never enters this branch. */
            logfreq += (detune - 7) * 12000;
        }
    } else {
        logfreq = (4458616 * (((coarse & 3) * 100) + fine)) >> 3;
        if (detune > 7) logfreq += 13457 * (detune - 7);
    }
    return logfreq;
}

void bb_msfa_voice_init(bb_msfa_voice_t *v, const uint8_t patch[155], uint8_t midi_note, uint8_t velocity)
{
    uint32_t op, i;
    int rates[4], levels[4];
    v->initialised = 1;
    v->key = midi_note;
    v->held = 1;
    v->fb_buf[0] = v->fb_buf[1] = 0;
    v->algorithm = patch[134] & 31u;
    v->feedback = patch[135] & 7u;
    for (op = 0; op < 6u; op++) {
        uint32_t off = op * 21u;
        int outlevel, level_scaling, rate_scaling;
        for (i = 0; i < 4u; i++) { rates[i] = patch[off+i]; levels[i] = patch[off+4u+i]; }
        outlevel = bb_scale_outlevel(patch[off+16u]);
        level_scaling = bb_scale_level(midi_note, patch[off+8u], patch[off+9u], patch[off+10u],
                                       patch[off+11u], patch[off+12u]);
        outlevel = bb_min_i(127, outlevel + level_scaling);
        outlevel <<= 5;
        outlevel += bb_scale_velocity(velocity, patch[off+15u]);
        outlevel = bb_max_i(0, outlevel);
        rate_scaling = bb_scale_rate(midi_note, patch[off+13u]);
        bb_env_init(&v->env[op], rates, levels, outlevel, rate_scaling);
        v->op[op].phase = 0;
        v->op[op].gain_out = 0;
        v->op[op].level_in = 0;
        v->op[op].freq = bb_freq_lookup(bb_osc_logfreq(midi_note, patch[off+17u], patch[off+18u],
                                                        patch[off+19u], patch[off+20u]));
    }
}

void bb_msfa_voice_keyup(bb_msfa_voice_t *v)
{
    uint32_t op;
    if (!v->initialised) return;
    v->held = 0;
    for (op = 0; op < 6u; op++) bb_env_keydown(&v->env[op], 0);
}

uint8_t bb_msfa_voice_active(const bb_msfa_voice_t *v)
{
    uint32_t op;
    if (!v->initialised) return 0;
    for (op = 0; op < 6u; op++)
        if (bb_msfa_algorithm_is_carrier(v->algorithm, (uint8_t)op) && bb_env_active(&v->env[op]))
            return 1;
    return 0;
}

void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N])
{
    uint32_t op, i;
    int fb_shift = v->feedback ? BB_FEEDBACK_BITDEPTH - v->feedback : 16;
    for (i = 0; i < BB_MSFA_N; i++) out[i] = 0;
    for (op = 0; op < 6u; op++) v->op[op].level_in = bb_env_getsample(&v->env[op]);
    bb_core_render(out, v->op, v->algorithm, v->fb_buf, fb_shift);
}
